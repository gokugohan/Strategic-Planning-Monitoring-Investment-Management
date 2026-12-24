from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.rbac.permissions import IsSystemAdmin

from . import services


def _answer(**extra):
    return Response({"data": services.dataset(), "status": services.status(), "public": services.public_count(), **extra})


@extend_schema(
    parameters=[
        OpenApiParameter(
            "sections", str, description="goals, indicators, budget, projects; with commas. Or: breakdowns"
        ),
        OpenApiParameter("id", int, description="One record of a single section"),
    ],
    responses={200: dict(type="array", items={"type": "object"})},
)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def references(request):
    """The published documents that the official figures on a page were taken from."""
    sections = request.query_params.get("sections", "").split(",")
    if sections == ["breakdowns"]:
        return Response(services.breakdown_references())
    pk = request.query_params.get("id")
    known = not set(sections) - set(services.SECTIONS)
    if not known or (pk is not None and (not pk.isdecimal() or len(sections) != 1)):
        return Response({"sections": ["Choose goals, indicators, budget or projects."]}, status=400)
    return Response(services.references(sections, int(pk) if pk else None))


def _sections(request) -> list[str] | None:
    chosen = request.data.get("sections", list(services.SECTIONS))
    if not isinstance(chosen, list) or not chosen or set(chosen) - set(services.SECTIONS):
        return None
    return [s for s in services.SECTIONS if s in chosen]


def _run(request, action):
    sections = _sections(request)
    if sections is None:
        return Response({"sections": ["Choose goals, indicators, budget or projects."]}, status=400)
    return _answer(result=action(sections))


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def official_data(request):
    """The published figures with their sources, and which of them are in the system."""
    return _answer()


@extend_schema(request=dict, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def official_data_load(request):
    """Adds the chosen ``sections``. Existing records are not overwritten."""
    return _run(request, lambda sections: services.load(request.user, sections))


@extend_schema(request=dict, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def official_data_purge(request):
    """Removes what was loaded from the chosen ``sections`` and is unchanged and unused."""
    return _run(request, services.purge)


@extend_schema(request=dict, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated, IsSystemAdmin])
def official_data_publish(request):
    """Shows the official indicators on the public page (``public``: true) or takes them off."""
    if not request.user.has_national_scope:  # as for a single indicator
        raise PermissionDenied("Only national planning staff can publish an indicator as open data.")
    public = request.data.get("public")
    if not isinstance(public, bool):
        raise ValidationError({"public": ["Use true or false."]})
    return _answer(result={"published" if public else "withdrawn": services.publish(public)})
