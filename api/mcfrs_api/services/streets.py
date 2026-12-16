"""County streets: is a street that was said on the county's list, and the number on it?

Source: Montgomery County GIS, `GDX/street_centerline` (50k segments, 9k names, address
ranges). Imported by `bin/import-streets` into a JSON snapshot that is never committed.
The decision: mcfrs-dispatch-transcribe `docs/adr/0010-county-addresses-and-places.md`.

A check answers and suggests; it never replaces what was said. Some real streets are missing
from the county's list, so "not_found" is a reason to look, not proof of a mistake.
"""

from __future__ import annotations

import difflib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

COUNTY_LAYER = "https://gis3.montgomerycountymd.gov/arcgis/rest/services/GDX/street_centerline/MapServer/0"
PAGE = 1000
FIELDS = "PRE_DIR,STREET_NAME,STREET_TYPE,SUF_DIR,L_F_ADD,L_T_ADD,R_F_ADD,R_T_ADD"
SNAPSHOT = Path(__file__).resolve().parents[2] / "var" / "streets.json"

#: The county's type codes as a dispatcher says them.
TYPES = {
    "ALY": "alley", "AVE": "avenue", "BLVD": "boulevard", "BYP": "bypass", "CIR": "circle", "CLOS": "close",
    "CRES": "crescent", "CT": "court", "CTR": "center", "CV": "cove", "DR": "drive", "END": "end",
    "ESP": "esplanade", "FARE": "fare", "HWY": "highway", "LN": "lane", "LOOP": "loop", "LP": "loop",
    "MEWS": "mews", "OVLK": "overlook", "PATH": "path", "PIKE": "pike", "PKWY": "parkway", "PL": "place",
    "PLZ": "plaza", "RD": "road", "RUN": "run", "SQ": "square", "ST": "street", "TER": "terrace",
    "TRL": "trail", "WALK": "walk", "WAY": "way",
}  # fmt: skip
#: In the layer, but nobody is dispatched to an address on one.
NOT_STREETS = {"BRG", "CUT", "DRW", "ENT", "EXIT", "LOT", "RAIL", "RAMP", "RIV", "TUNL"}
DIRECTIONS = {"N": "north", "S": "south", "E": "east", "W": "west"}
ALIKE = 0.8  # least likeness, spaces and type aside, for a suggestion


@dataclass(frozen=True)
class Street:
    name: str  # as said, lower case: "north example road"
    ranges: tuple[tuple[int, int], ...]  # house numbers, low to high, one per side of a segment


@dataclass(frozen=True)
class StreetCheck:
    status: str  # ok | number_not_on_street | number_unknown | not_found | no_list
    name: str | None = None  # the list's name for the street found
    suggestions: tuple[str, ...] = ()  # when not found: the list's names most like it


def merge_features(features: Iterable[dict]) -> list[Street]:
    """The layer's segments -> one Street per name, by name."""
    found: dict[str, set[tuple[int, int]]] = {}
    for f in features:
        a = f.get("attributes") or {}
        pre, name, kind, suf = ((a.get(k) or "").strip() for k in ("PRE_DIR", "STREET_NAME", "STREET_TYPE", "SUF_DIR"))
        if not name or kind in NOT_STREETS:
            continue
        parts = [DIRECTIONS.get(pre, pre), name, TYPES.get(kind, kind), DIRECTIONS.get(suf, suf)]
        ranges = found.setdefault(" ".join(" ".join(parts).lower().split()), set())
        for side in ("L", "R"):
            lo, hi = sorted((a.get(f"{side}_F_ADD") or 0, a.get(f"{side}_T_ADD") or 0))
            if lo:
                ranges.add((lo, hi))
    return [Street(name, tuple(sorted(r))) for name, r in sorted(found.items())]


def _keys(name: str) -> list[str]:
    """The forms under which a name is the same name. The list writes "odend hal" and "mc
    grath" where people write "Odend'hal" and "McGrath"; any other spacing is a spelling."""
    out = []
    for apostrophe in ("", " "):
        words = re.findall(r"[a-z0-9]+", re.sub("['’]", apostrophe, name.lower()))
        out.append(re.sub(r"\bmc (?=[a-z])", "mc", " ".join(words)))
    return list(dict.fromkeys(out))


def _without_direction(key: str) -> str:
    words = key.split()
    if len(words) > 2 and words[0] in DIRECTIONS.values():
        words = words[1:]
    if len(words) > 2 and words[-1] in DIRECTIONS.values():
        words = words[:-1]
    return " ".join(words)


def _core(key: str) -> tuple[str, str]:
    """(the name run together without its type, the type)"""
    words = _without_direction(key).split()
    kind = words.pop() if len(words) > 1 and words[-1] in TYPES.values() else ""
    return "".join(words), kind


class StreetIndex:
    def __init__(self, streets: Iterable[Street]) -> None:
        self.streets = list(streets)
        self._exact: dict[str, list[Street]] = {}
        self._undirected: dict[str, list[Street]] = {}
        for s in self.streets:
            for key in _keys(s.name):
                self._exact.setdefault(key, []).append(s)
                self._undirected.setdefault(_without_direction(key), []).append(s)
        self._cores = [(*_core(_keys(s.name)[0]), s.name) for s in self.streets]

    def __len__(self) -> int:
        return len(self.streets)

    def check(self, street: str, number: int | None = None) -> StreetCheck:
        if not self.streets:
            return StreetCheck("no_list")
        keys = _keys(street)
        found = [s for k in keys for s in self._exact.get(k, ())] or [
            s for k in keys for s in self._undirected.get(k, ())
        ]
        if not found:
            return StreetCheck("not_found", suggestions=self._alike(keys[0]))
        if number is None:
            return StreetCheck("ok", found[0].name)
        for s in found:
            if any(lo <= number <= hi for lo, hi in s.ranges):
                return StreetCheck("ok", s.name)
        known = any(s.ranges for s in found)
        return StreetCheck("number_not_on_street" if known else "number_unknown", found[0].name)

    def _alike(self, key: str, count: int = 3) -> tuple[str, ...]:
        core, kind = _core(key)
        scored = []
        for other, other_kind, name in self._cores:
            m = difflib.SequenceMatcher(None, core, other)
            if m.real_quick_ratio() >= ALIKE and m.quick_ratio() >= ALIKE and (r := m.ratio()) >= ALIKE:
                scored.append((-r - 0.05 * (kind == other_kind), name))
        return tuple(name for _, name in sorted(scored)[:count])


def save_snapshot(streets: Iterable[Street], path: Path = SNAPSHOT) -> int:
    rows = [[s.name, s.ranges] for s in streets]
    if not rows:
        raise ValueError("no streets to save: the snapshot is left as it was")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"importedAt": datetime.now(UTC).isoformat(), "streets": rows}))
    tmp.replace(path)
    return len(rows)


def load_snapshot(path: Path = SNAPSHOT) -> StreetIndex:
    if not path.exists():
        return StreetIndex([])
    rows = json.loads(path.read_text())["streets"]
    return StreetIndex(Street(name, tuple((lo, hi) for lo, hi in ranges)) for name, ranges in rows)


async def fetch_county_layer(client, layer: str = COUNTY_LAYER, page: int = PAGE) -> list[dict]:
    """Every segment's attributes; RuntimeError unless as many came as the layer says it has.
    `client` is an httpx.AsyncClient."""

    async def ask(**params) -> dict:
        r = await client.get(f"{layer}/query", params={"where": "1=1", "f": "json", **params}, timeout=120)
        r.raise_for_status()
        body = r.json()
        if "error" in body:
            raise RuntimeError(f"the county's server refused: {body['error'].get('message')}")
        return body

    total = (await ask(returnCountOnly="true"))["count"]
    out: list[dict] = []
    while feats := (
        await ask(
            outFields=FIELDS,
            returnGeometry="false",
            orderByFields="OBJECTID",
            resultOffset=len(out),
            resultRecordCount=page,
        )
    ).get("features"):
        out.extend(feats)
    if len(out) != total:
        raise RuntimeError(f"the county's server gave {len(out)} of {total} segments")
    return out
