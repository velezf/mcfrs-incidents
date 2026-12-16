"""The apparatus roster: where the units are, as of the revision data/README.md names."""

import pytest

from mcfrs_api import reference
from mcfrs_api.parsers.unit import parse_unit


def units(station: int) -> dict[str, bool]:
    return {a.unit: a.uncertain for a in reference.station(station).apparatus_parsed}


@pytest.mark.parametrize("unit, home", [("AT701", 1), ("AT704", 4), ("T725", 25), ("M707", 7), ("RE717", 17), ("A726B", 26)])
def test_units_the_2025_sources_lacked_are_listed(unit, home):
    assert unit in units(home)


@pytest.mark.parametrize("unit, home", [("AT705", 5), ("AT719", 19), ("AT724", 24), ("AT740", 40), ("PT725", 25)])
def test_aerials_that_moved_are_not_listed_at_their_old_station(unit, home):
    assert unit not in units(home)


def test_each_unit_is_listed_once():
    every = [a.unit for s in reference.stations() for a in s.apparatus_parsed]
    assert sorted({u for u in every if every.count(u) > 1}) == []


def test_a_unit_two_sources_list_is_not_uncertain():
    assert units(8)["A708B"] is False and units(32)["M732"] is False
    assert units(24)["A724B"] is True          # control: one source only


@pytest.mark.parametrize("unit, label, category", [
    ("PRS729", "Paramedic Rescue Squad", "rescue"), ("PAT708", "Paramedic Aerial Tower", "truck"), ("PT725", "Paramedic Truck", "truck"),
    ("PA841", "Paramedic Ambulance", "ambulance"), ("ALS742B", "ALS", "medic")])
def test_a_unit_with_a_medic_aboard_has_a_known_type(unit, label, category):
    u = parse_unit(unit)
    assert (u.known, u.type, u.role) == (True, label, "ALS")
    assert u.category.value.lower() == category
