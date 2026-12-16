import httpx
import pytest

from mcfrs_api.services.streets import (
    Street,
    StreetIndex,
    fetch_county_layer,
    load_snapshot,
    merge_features,
    save_snapshot,
)


def feature(name, type_, left=(0, 0), right=(0, 0), pre=" ", suf=" "):
    return {
        "attributes": {
            "PRE_DIR": pre,
            "STREET_NAME": name,
            "STREET_TYPE": type_,
            "SUF_DIR": suf,
            "L_F_ADD": left[0],
            "L_T_ADD": left[1],
            "R_F_ADD": right[0],
            "R_T_ADD": right[1],
        }
    }


FEATURES = [
    feature("SAMPLE ROCK", "LN", (100, 198), (101, 199)),
    feature("SAMPLE ROCK", "LN", (200, 298), (299, 201)),  # drawn from the high end
    feature("EXAMPLE WORLD", "BLVD", (3000, 3100), pre="N"),
    feature("ODEND HAL", "AVE", (1, 99)),
    feature("MC SAMPLE", "BLVD", (5400, 5498)),
    feature("SOURPLUM", "RD"),
    feature("METRO RED LINE", "RAIL"),
    feature(None, None),
]


@pytest.fixture
def index():
    return StreetIndex(merge_features(FEATURES))


def test_segments_become_one_street_named_as_it_is_said():
    streets = {s.name: s for s in merge_features(FEATURES)}
    assert streets["sample rock lane"].ranges == ((100, 198), (101, 199), (200, 298), (201, 299))
    assert "north example world boulevard" in streets


def test_what_is_not_a_street_is_left_out():
    assert not any("rail" in s.name or not s.name for s in merge_features(FEATURES))


def test_a_street_and_number_on_the_list_pass(index):
    said = [("Sample Rock Lane", 250), ("sample rock lane", None), ("North Example World Boulevard", 3050)]
    for street, number in said:
        r = index.check(street, number)
        assert (r.status, r.suggestions) == ("ok", ()), street


def test_a_number_outside_every_range_is_said(index):
    r = index.check("Sample Rock Lane", 9999)
    assert (r.status, r.name) == ("number_not_on_street", "sample rock lane")


def test_a_street_without_ranges_cannot_fail_on_its_number(index):
    assert index.check("Sourplum Road", 12).status == "number_unknown"


def test_a_direction_left_unsaid_still_matches(index):
    assert index.check("Example World Boulevard", 3050).name == "north example world boulevard"


def test_the_lists_own_spacing_of_odendhal_and_mc_is_not_a_misspelling(index):
    assert index.check("Odend'hal Avenue", 11).status == "ok"
    assert index.check("McSample Boulevard", 5411).status == "ok"


def test_another_spelling_is_not_found_and_only_suggested(index):
    r = index.check("Sour Plum Road")
    assert (r.status, r.name) == ("not_found", None)
    assert r.suggestions[0] == "sourplum road"


def test_nothing_alike_suggests_nothing(index):
    assert index.check("Zyzzyx Parkway").suggestions == ()


def test_an_empty_list_is_not_a_failed_street():
    assert StreetIndex([]).check("Sample Rock Lane").status == "no_list"


def test_snapshot_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    assert save_snapshot(merge_features(FEATURES), p) == 5
    assert load_snapshot(p).check("Sample Rock Lane", 101).status == "ok"
    assert len(load_snapshot(tmp_path / "missing.json")) == 0


def test_an_empty_import_never_replaces_the_snapshot(tmp_path):
    p = tmp_path / "s.json"
    save_snapshot([Street("sample rock lane", ())], p)
    with pytest.raises(ValueError):
        save_snapshot([], p)
    assert len(load_snapshot(p)) == 1


def client(pages, count):
    def answer(request):
        q = request.url.params
        if q.get("returnCountOnly") == "true":
            return httpx.Response(200, json={"count": count})
        return httpx.Response(200, json=pages.get(int(q["resultOffset"]), {"features": []}))

    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


async def test_fetch_pages_by_what_the_server_gives():
    pages = {0: {"features": FEATURES[:3]}, 3: {"features": FEATURES[3:]}}  # pages shorter than asked for
    async with client(pages, len(FEATURES)) as c:
        assert len(await fetch_county_layer(c)) == len(FEATURES)


async def test_a_fetch_cut_short_or_refused_is_an_error():
    async with client({0: {"features": FEATURES[:3]}}, len(FEATURES)) as c:
        with pytest.raises(RuntimeError, match="3 of 8"):
            await fetch_county_layer(c)
    async with client({0: {"error": {"message": "no"}}}, 8) as c:  # ArcGIS sends errors with status 200
        with pytest.raises(RuntimeError, match="no"):
            await fetch_county_layer(c)
