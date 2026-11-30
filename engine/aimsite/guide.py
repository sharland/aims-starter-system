"""The guided path: the shipped plain-language map of the management system, joined to
the index's clause table so each step shows where it stands and what to do next."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .clauses import ClauseRow, ref_matches

CATALOGUE = Path(__file__).resolve().parent / "data" / "iso42001.yaml"
STATE_NAMES = {"done": "In place", "progress": "In progress", "open": "Open", "missing": "Not in the index yet"}
STATE_COLOURS = {"done": "green", "progress": "amber", "open": "red", "missing": "none"}


@dataclass
class Step:
    id: str
    title: str
    refs: list[str]
    what: str
    produce: str
    tip: str
    needs: list[str]
    rows: list[ClauseRow] = field(default_factory=list)
    state: str = "missing"
    waiting_on: list["Step"] = field(default_factory=list)
    number: int = 0

    @property
    def state_name(self) -> str:
        return STATE_NAMES[self.state]

    @property
    def colour(self) -> str:
        return STATE_COLOURS[self.state]


@dataclass
class Guide:
    steps: list[Step]
    next_steps: list[Step]
    done: int
    labels: dict[str, str]


def load_catalogue(path: Path | None = None) -> dict:
    try:
        data = yaml.safe_load(Path(path or CATALOGUE).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {"steps": [], "refs": [], "groups": []}
    return {"steps": data.get("steps") or [], "refs": data.get("refs") or [], "groups": data.get("groups") or []}


def known_refs(catalogue: dict) -> set[str]:
    return {str(r["id"]) for r in catalogue.get("refs") or [] if r.get("id")}


def ref_labels(catalogue: dict) -> dict[str, str]:
    return {str(r["id"]): str(r.get("label", "")) for r in catalogue.get("refs") or [] if r.get("id")}


def _state(rows: list[ClauseRow]) -> str:
    if not rows:
        return "missing"
    colours = {r.colour for r in rows}
    if colours == {"green"}:
        return "done"
    if colours <= {"red", "none"}:
        return "open"
    return "progress"


def build_guide(catalogue: dict, clause_rows: list[ClauseRow], how_many: int = 4) -> Guide:
    """Each step takes the index rows that name any of its clauses. The next steps are the
    first few not yet in place, in the catalogue's order, which is a sensible working
    order; a step that leans on an unfinished one says so."""
    steps: list[Step] = []
    for n, raw in enumerate(catalogue.get("steps") or [], start=1):
        refs = [str(r) for r in raw.get("refs") or []]
        rows = [r for r in clause_rows if any(ref_matches(a, b) for a in refs for b in r.refs)]
        steps.append(Step(
            id=str(raw["id"]), title=str(raw.get("title", raw["id"])), refs=refs,
            what=" ".join(str(raw.get("what", "")).split()), produce=str(raw.get("produce", "")),
            tip=str(raw.get("tip", "")), needs=[str(x) for x in raw.get("needs") or []],
            rows=rows, state=_state(rows), number=n,
        ))
    by_id = {s.id: s for s in steps}
    for s in steps:
        s.waiting_on = [by_id[x] for x in s.needs if x in by_id and by_id[x].state != "done"]
    todo = [s for s in steps if s.state != "done"]
    return Guide(steps=steps, next_steps=todo[:how_many], done=len(steps) - len(todo), labels=ref_labels(catalogue))
