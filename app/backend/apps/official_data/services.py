"""Shows, loads and removes the official dataset (data/timor_leste.json).

The file holds published figures of Timor-Leste with the document, page and
address each of them comes from. Loading never overwrites what is in the system,
and removing never deletes what a person entered, changed or built upon.
"""

import json
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from functools import cache
from pathlib import Path

from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from apps.budget.models import BudgetAllocation, BudgetCeiling, Expenditure, FundingSource
from apps.datacollection.models import IndicatorValue
from apps.documents.models import Document
from apps.indicators.models import Indicator
from apps.organization.models import Ministry, Municipality, Sector
from apps.planning.models import Framework, Objective, Outcome, StrategicGoal
from apps.proposals.models import ProjectProposal
from apps.workflow.models import WorkflowDefinition, WorkflowInstance, WorkflowState

from .models import OfficialRecord

SECTIONS = ("goals", "indicators", "budget", "projects")
FILE = Path(__file__).parent / "data" / "timor_leste.json"

# Not content: they change without anybody editing the record.
BOOKKEEPING = {"id", "created_at", "updated_at", "updated_by_id", "deleted_at", "deleted_by_id"}


@cache
def dataset() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


def _source(source_id: str) -> dict:
    return next(s for s in dataset()["sources"] if s["id"] == source_id)


def _content(obj) -> dict:
    return {
        f.attname: str(getattr(obj, f.attname))
        for f in obj._meta.concrete_fields
        if f.attname not in BOOKKEEPING
    }


def _find(record: OfficialRecord):
    """The record of the system, also from the recycle bin; None when it is gone."""
    model = record.content_type.model_class()
    return model._base_manager.filter(pk=record.object_id).first() if model else None


def _live(record: OfficialRecord | None):
    obj = record and _find(record)
    return None if obj is None or getattr(obj, "is_deleted", False) else obj


# --- What is where ----------------------------------------------------------


def _entries(section: str) -> list[tuple[str, dict]]:
    data = dataset()
    if section == "goals":
        return [(f"goal:{g['code']}", g) for g in data["goals"]]
    if section == "indicators":
        return [(f"indicator:{i['code']}", i) for i in data["indicators"]]
    if section == "budget":
        return [(f"ceiling:{b['institution']}:{b['year']}", b) for b in data["budget"]]
    return [(f"project:{p['code']}", p) for p in data["projects"]]


def _in_the_way(section: str) -> set[str]:
    """Entries whose place is taken by a live record with the same code or year."""
    if section == "goals":
        codes = StrategicGoal.objects.filter(framework=Framework.SDP).values_list("code", flat=True)
        return {f"goal:{c}" for c in codes}
    if section == "indicators":
        codes = Indicator.objects.values_list("code", flat=True)
        return {f"indicator:{c}" for c in codes}
    if section == "budget":
        rows = BudgetCeiling.objects.values_list("ministry__code", "fiscal_year")
        return {f"ceiling:{code}:{year}" for code, year in rows}
    return {f"project:{c}" for c in ProjectProposal.objects.values_list("code", flat=True)}


def status() -> dict[str, dict[str, str]]:
    """For each entry: ``loaded``, ``changed`` (by a person since), ``taken``
    (the system has another record in its place) or ``absent``."""
    records = {r.key: r for r in OfficialRecord.objects.select_related("content_type")}
    answer = {}
    for section in SECTIONS:
        taken = _in_the_way(section)
        states = {}
        for key, _ in _entries(section):
            obj = _live(records.get(key))
            if obj is not None:
                states[key] = "loaded" if _content(obj) == records[key].loaded else "changed"
            else:
                states[key] = "taken" if key in taken else "absent"
        answer[section] = states
    return answer


# --- References under the pages ----------------------------------------------

MODELS = {
    "goals": StrategicGoal,
    "indicators": Indicator,
    "budget": BudgetCeiling,
    "projects": ProjectProposal,
}


def _cited_breakdowns(entry: dict) -> list[dict]:
    return [{k: b[k] for k in ("source", "locator", "url")} for b in entry.get("breakdowns", [])]


def _cited(section: str, entry: dict) -> list[dict]:
    """Every document an entry was taken from, with the place in it."""
    if section != "indicators":
        return [{"source": entry["source"], "page": entry["page"], "url": ""}]
    first = {"source": entry["source"], "locator": entry["locator"], "url": entry["url"]}
    others = [v for v in entry["values"] if v["source"] != entry["source"]]
    cited = [first] + [
        {"source": v["source"], "locator": v["locator"], "url": "", "year": v["year"]} for v in others
    ]
    cited += _cited_breakdowns(entry)
    if target := entry["target"]:
        cited.append(
            {
                "source": target["source"],
                "locator": target["locator"],
                "url": "",
                "year": target["year"],
            }
        )
    return cited


def loaded(kind: str) -> dict[int, str]:
    """The official records of a kind ("indicator", "goal", "project",
    "allocation") that are in the system now: id -> key."""
    records = {
        r.object_id: r
        for r in OfficialRecord.objects.filter(key__startswith=f"{kind}:").select_related("content_type")
    }
    if not records:
        return {}
    model = next(iter(records.values())).content_type.model_class()
    live = model.objects.filter(pk__in=records).values_list("pk", flat=True)
    return {pk: records[pk].key for pk in live}


def documents(keys) -> list[dict]:
    """The documents behind the entries with these keys, each one once with all
    its ``places``: page numbers, or a text such as "page 14, figure 2.2.2"."""
    # The money of an allocation is that of the ceiling, from one line of the source.
    keys = {k.replace("allocation:", "ceiling:") for k in keys}
    places: dict[str, dict] = {}
    for section in SECTIONS:
        for key, entry in _entries(section):
            if key in keys:
                for cite in _cited(section, entry):
                    place = cite.get("page") or cite["locator"]
                    places.setdefault(cite["source"], {})[place] = None
    return [{**s, "places": list(places[s["id"]])} for s in dataset()["sources"] if s["id"] in places]


def breakdown_references() -> list[dict]:
    """The documents of the figures by sex, disability and municipality."""
    keys = set(loaded("indicator").values())
    used = {
        cite["source"]
        for key, entry in _entries("indicators")
        if key in keys
        for cite in _cited_breakdowns(entry)
    }
    shown = ("id", "title", "publisher", "published", "status", "url")
    return [{k: s[k] for k in shown} for s in dataset()["sources"] if s["id"] in used]


def references(sections=SECTIONS, object_id: int | None = None) -> list[dict]:
    """The documents behind the official figures that are in the system now.

    With ``object_id``, of that one record and with the exact place; a goal also
    shows its indicators, so their documents follow."""
    found: dict[tuple, dict] = {}
    if object_id is not None and list(sections) == ["goals"]:
        sections = ["goals", "indicators"]
    for section in sections:
        model = MODELS[section]
        records = OfficialRecord.objects.filter(
            content_type=ContentType.objects.get_for_model(model)
        )
        if object_id is not None:
            of_goal = Indicator.objects.filter(goal_id=object_id).values("pk")
            records = records.filter(
                object_id__in=of_goal if "goals" in sections and section == "indicators" else [object_id]
            )
        live = set(model.objects.values_list("pk", flat=True))
        keys = {r.key for r in records if r.object_id in live}
        for key, entry in _entries(section):
            if key not in keys:
                continue
            for cite in _cited(section, entry):
                place = {} if object_id is None else {k: v for k, v in cite.items() if k != "source"}
                found[(cite["source"], *map(str, place.values()))] = {
                    **{k: _source(cite["source"])[k] for k in ("id", "title", "publisher", "published", "status")},
                    "url": _source(cite["source"])["url"],
                    **{k: v for k, v in place.items() if v},
                }
    return list(found.values())


# --- Loading ----------------------------------------------------------------


def _set(record: OfficialRecord, indicator: Indicator, field: str, value):
    """What this module sets later is not a change by a person."""
    setattr(indicator, field, value)
    indicator.save(update_fields=[field, "updated_at"])
    name = Indicator._meta.get_field(field).attname
    record.loaded[name] = str(getattr(indicator, name))
    record.save(update_fields=["loaded"])


def public_count() -> int:
    """How many official indicators are on the public page."""
    return Indicator.objects.filter(pk__in=loaded("indicator"), is_public=True).count()


@transaction.atomic
def publish(public: bool) -> int:
    """Puts the official indicators on the public page, or takes them off. One
    that a person changed is left to people, on the page of the indicator."""
    changed = 0
    for record in OfficialRecord.objects.filter(key__startswith="indicator:"):
        indicator = _live(record)
        if indicator and indicator.is_public != public and _content(indicator) == record.loaded:
            _set(record, indicator, "is_public", public)
            changed += 1
    return changed


def _dimensions(entry: dict) -> list[str]:
    return list(dict.fromkeys(b["dimension"] for b in entry.get("breakdowns", [])))


class _Loader:
    def __init__(self, user):
        self.user = user
        self.records = {r.key: r for r in OfficialRecord.objects.select_related("content_type")}
        self.added, self.kept = Counter(), Counter()
        self.new: list[OfficialRecord] = []
        self.institutions = {i["code"]: i for i in dataset()["institutions"]}
        self.ministries: dict[str, Ministry] = {}

    def remember(self, key: str, obj, **extra):
        self.records[key] = OfficialRecord(
            key=key,
            content_type=ContentType.objects.get_for_model(obj),
            object_id=obj.pk,
            loaded_by=self.user,
            **extra,
        )
        self.new.append(self.records[key])
        return obj

    def save_records(self):
        """All at once; an old line about a record that is gone is replaced."""
        kinds = defaultdict(list)
        for record in self.new:
            kinds[record.content_type].append(record)
        for kind, records in kinds.items():
            # Read back: the database keeps 4.0000 for 4.
            objects = kind.model_class()._base_manager.in_bulk([r.object_id for r in records])
            for record in records:
                record.loaded = _content(objects[record.object_id])
        OfficialRecord.objects.filter(key__in=[r.key for r in self.new]).delete()
        OfficialRecord.objects.bulk_create(self.new)

    def ministry(self, code: str) -> Ministry:
        if code in self.ministries:
            return self.ministries[code]
        entry, key = self.institutions[code], f"institution:{code}"
        ministry = Ministry.objects.filter(code=code).first()
        if ministry is None:
            ministry = self.remember(
                key,
                Ministry.objects.create(
                    code=code,
                    name=entry["name"],
                    sector=Sector.objects.filter(code=entry["sector"]).first(),
                ),
                previous_name="",
            )
            self.added["institutions"] += 1
        elif ministry.name != entry["name"] and _live(self.records.get(key)) is None:
            previous = ministry.name
            ministry.name = entry["name"]
            ministry.save()
            self.remember(key, ministry, previous_name=previous)
            self.added["renamed"] += 1
        self.ministries[code] = ministry
        return ministry

    def funding(self) -> FundingSource:
        source = FundingSource.objects.filter(code="government").first()
        return source or self.remember(
            "funding:government",
            FundingSource.objects.create(
                code="government",
                name="Government of Timor-Leste",
                source_type=FundingSource.SourceType.GOVERNMENT,
            ),
        )

    def goals(self, key: str, g: dict):
        source = _source(g["source"])
        cite = f"Source: {source['publisher']}, {source['title']}, page "
        goal = StrategicGoal.objects.create(
            framework=Framework.SDP,
            code=g["code"],
            title=g["title"],
            description=f"{g['description']}\n{cite}{g['page']}.",
            ministry=self.ministry(g["institution"]),
            target_year=g["target_year"],
            created_by=self.user,
        )
        others = {c["institution"] for c in g["chapters"]} - {g["institution"]}
        goal.supporting_ministries.set([self.ministry(code) for code in sorted(others)])
        self.remember(key, goal)
        # The lists show the newest first, so the last chapter goes in first.
        for c in reversed(g["chapters"]):
            shared = {
                "ministry": self.ministry(c["institution"]),
                "target_year": c["target_year"],
                "created_by": self.user,
            }
            outcome = self.remember(
                f"outcome:{c['code']}",
                Outcome.objects.create(
                    goal=goal,
                    code=c["code"],
                    title=c["title"],
                    description=f"{cite}{c['page']}.",
                    **shared,
                ),
            )
            for n, target in reversed(list(enumerate(c["targets"], 1))):
                objective = Objective.objects.create(
                    outcome=outcome,
                    title=target["text"],
                    description=f"{cite}{target['page']}.",
                    **shared,
                )
                self.remember(f"objective:{c['code']}.{n}", objective)
                self.added["targets"] += 1

    def link_indicators(self):
        """Puts the official indicators under the official goals, whichever came
        first. An indicator that a person put under a goal stays there."""
        for i in dataset()["indicators"]:
            record = self.records.get(f"indicator:{i['code']}")
            goal = _live(self.records.get(f"goal:{i['goal']}"))
            if goal and (indicator := _live(record)) and indicator.goal_id is None:
                _set(record, indicator, "goal", goal)

    def indicators(self, key: str, i: dict):
        source, target = _source(i["source"]), i["target"] or {}
        text = [i["description"], i["note"], f"Source: {source['publisher']}, {source['title']}, {i['locator']}."]
        if target:
            text.append(f"Target: {_source(target['source'])['title']}, {target['locator']}.")
        indicator = self.remember(
            key,
            Indicator.objects.create(
                code=i["code"],
                name=i["name"],
                description="\n".join(filter(None, text)),
                unit=i["unit"],
                direction=i["direction"],
                ministry=self.ministry(i["institution"]),
                baseline_value=i["baseline"]["value"],
                baseline_year=i["baseline"]["year"],
                target_value=target.get("value"),
                target_year=target.get("year"),
                valid_min=i["valid_min"],
                valid_max=i["valid_max"],
                disaggregations=_dimensions(i),
                created_by=self.user,
            ),
        )
        self.values(indicator, i)

    def values(self, indicator: Indicator, i: dict):
        """The values that were not loaded before. What a person entered for the
        same period and group stays, and what a person deleted stays deleted."""
        rows = [("", v["year"], {"": v["value"]}) for v in i["values"]]
        rows += [(b["dimension"], b["year"], b["values"]) for b in i.get("breakdowns", [])]
        there = set(indicator.values.values_list("dimension", "period_year", "category"))
        for dimension, year, groups in rows:
            for category, number in groups.items():
                key = f"value:{i['code']}:{year}" + (f":{dimension}:{category}" if dimension else "")
                if key in self.records or (dimension, year, category) in there:
                    continue
                value = IndicatorValue.objects.create(
                    indicator=indicator,
                    period_year=year,
                    dimension=dimension,
                    category=category,
                    value=number,
                    recorded_by=self.user,
                )
                self.remember(key, value)
                self.added["values"] += 1

    def complete(self, i: dict):
        """Adds what a newer version of the dataset knows about an indicator
        that was loaded earlier and that nobody changed."""
        record = self.records[f"indicator:{i['code']}"]
        indicator = _live(record)
        if missing := [d for d in _dimensions(i) if d not in indicator.disaggregations]:
            _set(record, indicator, "disaggregations", [*indicator.disaggregations, *missing])
        self.values(indicator, i)

    def budget(self, key: str, b: dict):
        ministry, year = self.ministry(b["institution"]), b["year"]
        source = _source(b["source"])
        place = f"{ministry.code}:{year}"
        self.remember(
            key, BudgetCeiling.objects.create(ministry=ministry, fiscal_year=year, amount=b["final"])
        )
        allocation = self.remember(
            f"allocation:{place}",
            BudgetAllocation.objects.create(
                title=f"State budget {year}, all expenditure",
                ministry=ministry,
                fiscal_year=year,
                amount=b["final"],
                funding_source=self.funding(),
                created_by=self.user,
            ),
        )
        expenditure = Expenditure.objects.create(
            allocation=allocation,
            date=date.fromisoformat(b["until"]),
            amount=b["spent"],
            description=f"Spent until {b['until']}. {source['title']}, page {b['page']}.",
            recorded_by=self.user,
        )
        self.remember(f"expenditure:{place}", expenditure)

    def projects(self, key: str, p: dict):
        source = _source(p["source"])
        money = lambda n: f"US$ {n:,}"  # noqa: E731
        facts = [
            f"Name in the source: {p['original_title']}",
            f"Contractor: {p['contractor']}",
            f"Contract signed: {p['signed']}",
            f"Value at signing: {money(p['initial_value'])}; value now: {money(p['value'])}",
            f"Paid by 31 December 2024: {money(p['paid'])}; still to pay: {money(p['balance'])}",
            f"Source: {source['publisher']}, {source['title']}, page {p['page']}.",
        ]
        project = ProjectProposal.objects.create(
            code=p["code"],
            title=p["title"],
            description="\n".join(facts),
            ministry=self.ministry(p["institution"]),
            municipality=Municipality.objects.filter(code=p["municipality"]).first(),
            estimated_cost=Decimal(p["value"]),
            created_by=self.user,
        )
        # The contract is signed, so the project does not wait for a decision.
        definition = WorkflowDefinition.objects.filter(
            entity_type="project_proposal", is_active=True
        ).first()
        approved = WorkflowState.objects.filter(definition=definition, is_approved=True).first()
        if approved is None:
            raise ValueError("The workflow of project proposals has no approved state.")
        WorkflowInstance.objects.create(
            definition=definition,
            current_state=approved,
            content_type=ContentType.objects.get_for_model(project),
            object_id=project.pk,
        )
        self.remember(key, project)


@transaction.atomic
def load(user, sections=SECTIONS) -> dict:
    loader = _Loader(user)
    now = status()
    for section in sections:
        entries = _entries(section)
        for key, entry in reversed(entries) if section == "goals" else entries:
            if now[section][key] == "absent":
                getattr(loader, section)(key, entry)
                loader.added[section] += 1
            else:
                loader.kept[section] += 1
                if section == "indicators" and now[section][key] == "loaded":
                    loader.complete(entry)
    loader.save_records()
    loader.link_indicators()
    return {"added": dict(loader.added), "kept": dict(loader.kept)}


# --- Removing ---------------------------------------------------------------

# Records that rest on others go first. Institutions are left for the end.
ORDER = {
    "goals": ["objective", "outcome", "goal"],
    "indicators": ["value", "indicator"],
    "budget": ["expenditure", "allocation", "ceiling"],
    "projects": ["project"],
}


def _in_use(model, ids: list[int]) -> set[int]:
    """Those that another record, also one in the recycle bin, refers to."""
    used = set()
    for rel in model._meta.related_objects:
        if rel.related_model is not WorkflowInstance:
            field = rel.field.name
            rows = rel.related_model._base_manager.filter(**{f"{field}__in": ids})
            used.update(rows.values_list(field, flat=True))
    kind = ContentType.objects.get_for_model(model)
    files = Document.all_objects.filter(content_type=kind, object_id__in=ids)
    return used | set(files.values_list("object_id", flat=True))


def _remove(record: OfficialRecord, obj, used: set[int]) -> str:
    if obj is None:
        return "gone"
    if record.previous_name:  # it was here before: give the name back
        if obj.name == record.loaded["name"]:
            obj.name = record.previous_name
            obj.save()
        return "renamed"
    in_bin = getattr(obj, "is_deleted", False)
    if obj.pk in used or (not in_bin and _content(obj) != record.loaded):
        return "kept"
    obj.hard_delete()
    return "removed"


@transaction.atomic
def purge(sections=SECTIONS) -> dict:
    removed, kept = Counter(), Counter()

    def clear(kind: str, name: str):
        rows = list(
            OfficialRecord.objects.filter(key__startswith=f"{kind}:").select_related("content_type")
        )
        if not rows:
            return
        model = rows[0].content_type.model_class()  # one kind is one model
        ids = [r.object_id for r in rows]
        objects, used = model._base_manager.in_bulk(ids), _in_use(model, ids)
        done = []
        for record in rows:
            result = _remove(record, objects.get(record.object_id), used)
            if result == "kept":
                kept[name] += 1
                continue
            done.append(record.pk)
            if result != "gone":
                removed[name] += 1
        OfficialRecord.objects.filter(pk__in=done).delete()

    if "goals" in sections:
        for record in OfficialRecord.objects.filter(key__startswith="indicator:"):
            indicator = _live(record)
            if indicator and indicator.goal_id and str(indicator.goal_id) == record.loaded["goal_id"]:
                _set(record, indicator, "goal", None)
    for section in sections:
        for kind in ORDER[section]:
            clear(kind, section if kind in ("goal", "indicator", "ceiling", "project") else f"{kind}s")
    if "budget" in sections:
        clear("funding", "funding")
    # A corrected name stays while official data still uses the institution.
    if not OfficialRecord.objects.exclude(key__startswith="institution:").exists():
        clear("institution", "institutions")
    return {"removed": dict(removed), "kept": dict(kept)}
