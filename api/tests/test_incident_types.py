"""County incident types: the CONSOLIDATED INCIDENT TYPES tab of the MCFRS Incident Type and
Response Plan Matrix, shipped as mcfrs_api/data/incident_types.csv (provenance in
mcfrs_api/data/README.md). mcfrs-dispatch-transcribe matches dispatch radio against it."""

from __future__ import annotations

import tomllib
from pathlib import Path

from mcfrs_api.parsers.incident_type import (
    INCIDENT_TYPES,
    descriptions,
    families,
    find_family,
    find_incident_types,
    incident_family,
)

PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"


def test_every_row_of_the_county_table_is_loaded() -> None:
    assert len(INCIDENT_TYPES) == 576
    # UPIC and UTECH each appear twice, with two wordings ("UPGRADE - PIC", "UPGRADE PIC").
    assert len({t.code for t in INCIDENT_TYPES}) == 574


def test_a_row_keeps_its_code_plan_priority_and_package() -> None:
    [t] = [t for t in INCIDENT_TYPES if t.code == "ABDPN1"]
    assert (t.description, t.response_plan, t.priority) == ("ABDOMINAL PAIN - ALS1", "ALS1", 3)
    assert t.response_package.startswith("1 ALS, 1 TRANSPORT")
    assert t.police_incident is None                     # "[NULL]" in the county's table


def test_a_row_with_a_police_incident_keeps_it() -> None:
    [t] = [t for t in INCIDENT_TYPES if t.code == "AIRALERT"]
    assert t.police_incident == "PLANEDN"


def test_a_description_is_found_whatever_its_case_and_spacing() -> None:
    assert [t.code for t in find_incident_types("  abdominal  pain - als1 ")] == ["ABDPN1"]


def test_a_description_shared_by_several_codes_finds_them_all() -> None:
    found = find_incident_types("FIRE ALARM")
    assert len(found) > 1
    assert all(t.description == "FIRE ALARM" for t in found)


def test_an_unknown_or_empty_description_finds_nothing() -> None:
    assert find_incident_types("ZORBING") == ()
    assert find_incident_types("") == ()


def test_descriptions_are_unique_and_in_the_tables_order() -> None:
    d = descriptions()
    assert len(d) == len(set(d)) == 529
    assert d[0] == "ABDOMINAL PAIN - ALS1"


# --- families: the type as the dispatcher reads it, without the level or (POL) -------------

def test_a_family_drops_the_level_and_the_police_marker_and_evens_out_hyphens() -> None:
    assert incident_family("CHEST PAIN - ALS2") == "CHEST PAIN"
    assert incident_family("HOUSE FIRE (POL)") == "HOUSE FIRE"
    assert incident_family("FALL - CARDIAC ARREST - ALS2 (POL)") == "FALL - CARDIAC ARREST"
    assert incident_family("ELEVATED STRUCTURE FIRE - WITH INJURIES - BLS") == "ELEVATED STRUCTURE FIRE - WITH INJURIES"
    assert incident_family("FIRE ALARM-FIRE ROUTINE RESPONSE") == "FIRE ALARM - FIRE ROUTINE RESPONSE"
    assert incident_family("DEFECTIVE APPLIANCE - WITH  INJURIES") == "DEFECTIVE APPLIANCE - WITH INJURIES"


def test_a_word_that_only_starts_with_als_is_kept() -> None:
    assert incident_family("SOMETHING - ALSEMSDO") == "SOMETHING - ALSEMSDO"


def test_families_are_unique_and_in_the_tables_order() -> None:
    f = families()
    assert len(f) == len(set(f)) == 404
    assert f[0] == "ABDOMINAL PAIN"


def test_a_family_finds_every_row_of_its_type_whatever_the_case() -> None:
    found = find_family("  chest  pain ")
    assert sorted(t.description for t in found) == ["CHEST PAIN - ALS1", "CHEST PAIN - ALS2", "CHEST PAIN - BLS"]
    assert find_family("ZORBING") == ()
    assert find_family("") == ()


def test_the_data_files_are_declared_as_package_data() -> None:
    # setuptools leaves data files out of a built package unless package-data names them,
    # and mcfrs-dispatch-transcribe installs mcfrs-api as a package (a uv git dependency).
    config = tomllib.loads(PYPROJECT.read_text())
    patterns = config["tool"]["setuptools"]["package-data"]["mcfrs_api"]
    assert {"data/*.csv", "data/*.json"} <= set(patterns)
