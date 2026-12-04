"""County incident types: the CONSOLIDATED INCIDENT TYPES tab of the MCFRS Incident Type and
Response Plan Matrix, shipped byte-for-byte as mcfrs_api/data/incident_types.csv (provenance
in mcfrs_api/data/README.md).

Each row is one CAD incident type: its code (the table's FE column), the description the
dispatcher's system uses, the response plan, the priority (0 to 9), the associated police
incident and the response package. A description can belong to several codes ("FIRE ALARM"),
and two codes appear twice with two wordings (UPIC, UTECH), so lookups return every row.

These are the county's incident types; `call_type.py` keeps the dashboard's coarser
categories, which a description can still be classified into.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from importlib import resources

_HEADER = ["FE", "INCIDENT DESCRIPTION", "RESPONSE PLAN", "PRIORITY", "ASSOCIATED POLICE INCIDENT"]


@dataclass(frozen=True)
class IncidentType:
    code: str
    description: str
    response_plan: str
    priority: int
    police_incident: str | None      # None where the table says [NULL]
    response_package: str


def _key(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().upper()


def _load() -> tuple[IncidentType, ...]:
    text = resources.files("mcfrs_api.data").joinpath("incident_types.csv").read_text(encoding="utf-8")
    rows = list(csv.reader(io.StringIO(text)))
    # Row 0 is the county's note ("These Incident Types supercede all previous versions."),
    # row 1 the header; a changed layout should fail loudly, not load shifted columns.
    if len(rows) < 2 or [c.strip() for c in rows[1][:5]] != _HEADER:
        header = rows[1][:5] if len(rows) > 1 else None
        raise ValueError(f"incident_types.csv: unexpected header {header!r}")
    out = []
    for row in rows[2:]:
        if not any(cell.strip() for cell in row):
            continue
        code, description, plan, priority, police, package = (cell.strip() for cell in row[:6])
        out.append(IncidentType(code, description, plan, int(priority),
                                None if police in ("", "[NULL]") else police, package))
    return tuple(out)


INCIDENT_TYPES: tuple[IncidentType, ...] = _load()

_BY_DESCRIPTION: dict[str, tuple[IncidentType, ...]] = {}
for _t in INCIDENT_TYPES:
    _BY_DESCRIPTION[_key(_t.description)] = _BY_DESCRIPTION.get(_key(_t.description), ()) + (_t,)


def find_incident_types(text: str) -> tuple[IncidentType, ...]:
    """Every row whose description is `text`, ignoring case and runs of spaces; () if none."""
    return _BY_DESCRIPTION.get(_key(text), ())


def descriptions() -> tuple[str, ...]:
    """Each description once, in the table's order."""
    return tuple(dict.fromkeys(t.description for t in INCIDENT_TYPES))


_POLICE = re.compile(r"\s*\(POL\)")
_LEVEL = re.compile(r"\s*-\s*(?:ALS ?[12]?|BLS)\b")
_HYPHEN = re.compile(r"\s*-\s*")


def incident_family(description: str) -> str:
    """The incident type as a dispatcher reads it: without the ALS/BLS level and the (POL)
    police-notification marker, with hyphens and spaces evened out. "CHEST PAIN - ALS2" and
    "CHEST PAIN - BLS" are both CHEST PAIN; "HOUSE FIRE (POL)" is HOUSE FIRE."""
    text = _LEVEL.sub("", _POLICE.sub("", description))
    return _key(_HYPHEN.sub(" - ", text))


_BY_FAMILY: dict[str, tuple[IncidentType, ...]] = {}
for _t in INCIDENT_TYPES:
    _BY_FAMILY[incident_family(_t.description)] = _BY_FAMILY.get(incident_family(_t.description), ()) + (_t,)


def families() -> tuple[str, ...]:
    """Each family once, in the table's order."""
    return tuple(_BY_FAMILY)


def find_family(text: str) -> tuple[IncidentType, ...]:
    """Every row of the family `text` names, ignoring case and spacing; () if none."""
    return _BY_FAMILY.get(incident_family(text), ()) if text.strip() else ()
