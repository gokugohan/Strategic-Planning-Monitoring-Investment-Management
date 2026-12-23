"""Report builder (Spec §8.13 "custom report builder", SRS RPT-009): choose a
dataset, columns and filters, look at the result, save the choice, export it."""

from dataclasses import dataclass

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from apps.rbac.permissions import HasInternalAccess

from . import donor_report
from .exporters import FORMATS, with_columns
from .filters import parse_filters
from .models import SavedReport
from .reports import REPORTS

MAX_SAVED = 100


@dataclass(frozen=True)
class Dataset:
    """What the builder needs to know of a report."""

    key: str
    name: str
    description: str
    columns: list[tuple[str, str]]  # for the donor report: its sections
    filters: tuple[str, ...]
    required: tuple[str, ...]
    formats: list[str]


def datasets() -> dict[str, Dataset]:
    found = {
        r.key: Dataset(r.key, r.name, r.description, r.columns, r.filters, (), FORMATS)
        for r in REPORTS.values()
    }
    found[donor_report.KEY] = Dataset(
        donor_report.KEY, "Donor report",
        "What one funding source paid for in a fiscal year, in the sections you choose.",
        donor_report.SECTIONS, ("funding_source", "year"), ("funding_source", "year"),
        donor_report.DONOR_FORMATS,
    )
    return found


def chosen_columns(dataset: Dataset, columns) -> list[str]:
    """Known columns in the dataset's own order; none chosen means all."""
    known = [key for key, _ in dataset.columns]
    unknown = sorted(set(columns) - set(known))
    if unknown:
        raise ValidationError({"columns": [f"Unknown column: {unknown[0]}."]})
    return [key for key in known if key in columns]


def narrowed(report, params):
    """The report with the columns and title asked for in the query."""
    columns = [c for c in params.get("columns", "").split(",") if c]
    title = params.get("title", "").strip()[:120]
    return with_columns(report, chosen_columns(datasets()[report.key], columns), title)


class SavedReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedReport
        fields = ["id", "name", "dataset", "columns", "filters", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def validate(self, attrs):
        def current(field, default):
            return attrs.get(field, getattr(self.instance, field, default))

        dataset = datasets().get(current("dataset", ""))
        if dataset is None:
            raise ValidationError({"dataset": ["Unknown report."]})
        columns, filters = current("columns", []), current("filters", {})
        if not isinstance(columns, list) or not all(isinstance(c, str) for c in columns):
            raise ValidationError({"columns": ["Give a list of columns."]})
        if not isinstance(filters, dict):
            raise ValidationError({"filters": ["Give the filters by name."]})
        attrs["columns"] = chosen_columns(dataset, columns)
        # Checked as in an export, and kept as the text of the query.
        parsed = parse_filters({k: str(v) for k, v in filters.items() if v}, dataset.filters)
        attrs["filters"] = {k: str(v) for k, v in parsed.items()}
        if self.instance is None:
            if self.context["request"].user.saved_reports.count() >= MAX_SAVED:
                raise ValidationError({"detail": "You have too many saved reports. Delete one first."})
        return attrs


@extend_schema(tags=["reports"])
class SavedReportViewSet(viewsets.ModelViewSet):
    """Everybody sees and changes only their own."""

    permission_classes = [IsAuthenticated, HasInternalAccess]
    serializer_class = SavedReportSerializer
    queryset = SavedReport.objects.all()

    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user.pk)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
