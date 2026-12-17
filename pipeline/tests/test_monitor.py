"""Tests for the Hitzeviertel-Monitor data: hand-computable fixture through
compute_monitor, a sourcing contract on the real monitor.json (extends the
claim-level attribution rule, ADR 0001, to the monitor's claim types), and
golden numbers pinned to the current data vintages."""

import json
from pathlib import Path

import pytest

from compute_monitor import compute_monitor

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "site" / "data"

AREA_CLAIM_IDS = ["residents-status", "heat-day", "heat-night", "canopy", "hitzeviertel"]
# Residents come from the MSS; every mean and share is weighted by them.
STAT_SOURCES = {
    "lors": ["lor"],
    "population": ["mss"],
    "hitzeviertel": ["uga", "kang"],
    "pet14h_mean": ["klima", "mss"],
    "t2m04h_mean": ["klima", "mss"],
    "canopy_pct_mean": ["veg", "mss"],
    "pop_share_below_mark_pct": ["veg", "mss", "rule"],
}
SCOPE_SOURCES = ["lor", "mss", "uga", "kang", "klima", "veg", "rule"]


def row(plr_id, bez, ew, status, status_class, pet14h, t2m04h, canopy_pct, thermal):
    return {
        "plr_id": plr_id, "plr_name": f"PR {plr_id}", "bez_name": bez, "ew": ew,
        "mss_status_index": status, "mss_status_class": status_class,
        "pet14h": pet14h, "t2m04h": t2m04h, "canopy_pct": canopy_pct,
        "thermal_class": thermal,
    }


ROWS = [
    row("A1", "Alpha", 1000, 1, "hoch", 39.0, 18.0, 10.0, "hoch"),
    row("A2", "Alpha", 3000, 4, "sehr niedrig", 34.0, 18.0, 35.0, "mittel"),
    row("B1", "Beta", 2000, 3, "niedrig", 37.5, 17.0, 20.0, "hoch"),
    row("B2", "Beta", 2000, None, "Planungsraum ohne Zuordnung", 36.0, 16.0, 30.0, "gering"),
]
# Berlin values as stats.json would carry them, computed by hand (8000 people):
# pet14h (39*1000 + 34*3000 + 37.5*2000 + 36*2000) / 8000 = 36.0
# t2m04h (18*1000 + 18*3000 + 17*2000 + 16*2000) / 8000 = 17.25
# canopy (10*1000 + 35*3000 + 20*2000 + 30*2000) / 8000 = 26.875 -> 26.88
# canopy >= 30 %: A2 + B2 = 5000 of 8000 = 62.5 %
STATS = {
    "total_lors": 4,
    "total_population": 8000,
    "heat": {"berlin_pet14h_mean": 36.0, "berlin_t2m04h_mean": 17.25},
    "canopy": {"berlin_canopy_pct_mean": 26.88, "pop_share_canopy_30plus_pct": 62.5},
}


@pytest.fixture(scope="module")
def mini():
    return compute_monitor(ROWS, STATS)


def claim_text(area, claim_id):
    return next(c["text_de"] for c in area["claims"] if c["id"] == claim_id)


def test_ranks_worst_first_with_ties_by_plr_id(mini):
    # pet14h hottest first: A1 39 > B1 37.5 > B2 36 > A2 34
    # t2m04h warmest first: A1 and A2 tie at 18.0 -> plr_id order; B1 17; B2 16
    # canopy_pct lowest first: A1 10 < B1 20 < B2 30 < A2 35
    assert {pid: a["rank"] for pid, a in mini["areas"].items()} == {
        "A1": {"pet14h": 1, "t2m04h": 1, "canopy_pct": 1},
        "A2": {"pet14h": 4, "t2m04h": 2, "canopy_pct": 4},
        "B1": {"pet14h": 2, "t2m04h": 3, "canopy_pct": 2},
        "B2": {"pet14h": 3, "t2m04h": 4, "canopy_pct": 3},
    }


def test_canopy_gap_and_hitzeviertel_flag(mini):
    areas = mini["areas"]
    # gap = max(0, 30 - canopy): 20, none above the mark, 10, none at exactly 30
    assert {pid: a["canopy_gap"] for pid, a in areas.items()} == {
        "A1": 20.0, "A2": 0, "B1": 10.0, "B2": 0,
    }
    assert {pid: a["hitzeviertel"] for pid, a in areas.items()} == {
        "A1": True, "A2": False, "B1": True, "B2": False,
    }


def test_bezirk_scope_is_weighted_by_people(mini):
    alpha = next(s for s in mini["scopes"]["bezirke"] if s["name"] == "Alpha")
    assert alpha == {
        "name": "Alpha", "lors": 2, "population": 4000, "hitzeviertel": 1,
        # (39*1000 + 34*3000) / 4000; an unweighted mean would give 36.5
        "pet14h_mean": 35.25,
        "t2m04h_mean": 18.0,
        # (10*1000 + 35*3000) / 4000
        "canopy_pct_mean": 28.75,
        # A1 (1000 people) is below 30 % canopy
        "pop_share_below_mark_pct": 25.0,
        "sources": SCOPE_SOURCES,
        "stat_sources": STAT_SOURCES,
    }


def test_berlin_scope_reads_stats(mini):
    assert mini["scopes"]["berlin"] == {
        "name": "Berlin", "lors": 4, "population": 8000, "hitzeviertel": 2,
        "pet14h_mean": 36.0, "t2m04h_mean": 17.25, "canopy_pct_mean": 26.88,
        "pop_share_below_mark_pct": 37.5,
        "sources": SCOPE_SOURCES,
        "stat_sources": STAT_SOURCES,
    }


def test_hitzeviertel_block_on_fixture(mini):
    hv = mini["hitzeviertel"]
    # flagged: A1 (1000, status hoch, 10 %) and B1 (2000, niedrig, 20 %)
    assert {k: hv[k] for k in ("count", "population", "pop_share_pct", "low_status_count",
                               "low_status_population", "below_mark_count")} == {
        "count": 2, "population": 3000, "pop_share_pct": 37.5,
        "low_status_count": 1, "low_status_population": 2000, "below_mark_count": 2,
    }
    assert hv["claims"][0]["text_de"] == (
        "2 der 4 Planungsräume stuft der Umweltgerechtigkeitsatlas als thermisch hoch "
        "belastet ein. Dort leben 3.000 Menschen, 37,5 % der Berliner:innen."
    )


def test_heat_claim_above_below_and_at_mean(mini):
    areas = mini["areas"]
    assert claim_text(areas["A1"], "heat-day") == (
        "Die gefühlte Temperatur um 14 Uhr (PET) beträgt im Modell 39,00 °C. Das sind "
        "3,00 °C über dem Berliner Mittel von 36,00 °C. Rang 1 von 4, heißeste zuerst."
    )
    assert "Das sind 2,00 °C unter dem Berliner Mittel von 36,00 °C." in claim_text(
        areas["A2"], "heat-day")
    assert "Das entspricht dem Berliner Mittel von 36,00 °C." in claim_text(
        areas["B2"], "heat-day")
    assert claim_text(areas["A1"], "heat-night") == (
        "Die Lufttemperatur um 4 Uhr beträgt im Modell 18,00 °C. Das sind 0,75 °C über "
        "dem Berliner Mittel von 17,25 °C. Rang 1 von 4, wärmste zuerst."
    )


def test_canopy_status_and_hitzeviertel_claims(mini):
    areas = mini["areas"]
    assert claim_text(areas["A1"], "canopy") == (
        "Der Baumkronenanteil beträgt 10,0 % (Berliner Mittel 26,88 %). Bis zur 30-%-Marke "
        "der 3-30-300-Regel fehlen 20,0 Prozentpunkte. Rang 1 von 4, geringster Anteil zuerst."
    )
    assert "Der Planungsraum erreicht die 30-%-Marke der 3-30-300-Regel." in claim_text(
        areas["B2"], "canopy")
    assert claim_text(areas["A1"], "residents-status") == (
        "In PR A1 (Alpha) leben 1.000 Einwohner:innen. Der Sozialstatus ist „hoch“."
    )
    assert claim_text(areas["B2"], "residents-status").endswith(
        "Der Planungsraum trägt keinen Sozialstatus (ohne Zuordnung).")
    assert "ist der Planungsraum ein Hitzeviertel." in claim_text(areas["A1"], "hitzeviertel")
    assert claim_text(areas["A2"], "hitzeviertel") == (
        "Der Umweltgerechtigkeitsatlas stuft die thermische Belastung als „mittel“ ein. "
        "Nach dieser Rekonstruktion ist der Planungsraum kein Hitzeviertel. "
        "Die amtliche Liste des Senats ist nicht eingebunden."
    )


def test_area_without_residents_reads_naturally():
    empty = row("B3", "Beta", 0, None, "Planungsraum ohne Zuordnung", 30.0, 15.0, 50.0, "gering")
    area = compute_monitor(ROWS + [empty], STATS)["areas"]["B3"]
    assert claim_text(area, "residents-status") == (
        "PR B3 (Beta) hat keine gemeldeten Einwohner:innen. "
        "Der Planungsraum trägt keinen Sozialstatus (ohne Zuordnung)."
    )


def test_hitzeviertel_cites_the_law(mini):
    hv = mini["hitzeviertel"]
    assert hv["sources"] == ["uga", "kang"]
    assert all({"uga", "kang"} <= set(c["sources"]) for c in hv["claims"])
    for area in mini["areas"].values():
        hv_claim = next(c for c in area["claims"] if c["id"] == "hitzeviertel")
        assert hv_claim["sources"] == ["uga", "kang"]
    definition = hv["definition_de"]
    assert "rekonstruiert, nicht amtlich" in definition
    assert ("Nach § 2 Nr. 4 KAnGBln sind Hitzeviertel „mindestens die Planungsräume, die "
            "der Senat mit dem Umweltgerechtigkeitsatlas des Jahres 2021/22 als thermisch "
            "hoch belastete Planungsräume eingestuft hat“.") in definition
    assert definition.endswith("Die amtliche Liste des Senats ist nicht eingebunden.")


def test_low_status_count_is_flagged_as_approximation(mini):
    # § 5 Abs. 2 KAnGBln ranks by MSS 2023; the dataset carries MSS 2025.
    low = next(c for c in mini["hitzeviertel"]["claims"] if c["id"] == "hv-low-status")
    assert low["text_de"].endswith(
        "Weil § 5 Abs. 2 KAnGBln nach dem Gesamtindex des MSS 2023 priorisiert und dieser "
        "Datensatz das MSS 2025 nutzt, ist die Zahl eine Näherung."
    )
    assert {"kang", "mss"} <= set(low["sources"])


@pytest.fixture(scope="module")
def monitor():
    path = DATA_DIR / "monitor.json"
    if not path.exists():
        pytest.fail("monitor.json missing — run pipeline/compute_monitor.py first")
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def dataset_rows():
    dataset = json.loads((DATA_DIR / "lor_dataset.geojson").read_text(encoding="utf-8"))
    return [f["properties"] for f in dataset["features"]]


def test_every_monitor_claim_is_sourced(monitor, dataset_rows):
    registry = monitor["sources"]
    for key, label in registry.items():
        assert any(provider in label for provider in (
            "SenStadt", "Geoportal", "Konijnendijk", "GVBl.")), f"unrecognized source {key}"
    hv = monitor["hitzeviertel"]
    sourced = (
        [(f"indicator {i['key']}", i) for i in monitor["indicators"]]
        + [("scope Berlin", monitor["scopes"]["berlin"])]
        + [(f"scope {s['name']}", s) for s in monitor["scopes"]["bezirke"]]
        + [("hitzeviertel", hv)]
        + [(c["id"], c) for c in hv["claims"]]
        + [(f"{pid} {c['id']}", c) for pid, a in monitor["areas"].items() for c in a["claims"]]
    )
    for label, item in sourced:
        assert item["sources"], f"{label} has no sources"
        assert all(k in registry for k in item["sources"]), f"unknown source key in {label}"
    for scope in [monitor["scopes"]["berlin"], *monitor["scopes"]["bezirke"]]:
        numbers = [k for k, v in scope.items() if isinstance(v, (int, float))]
        assert sorted(scope["stat_sources"]) == sorted(numbers), scope["name"]
        for stat, keys in scope["stat_sources"].items():
            assert keys and all(k in registry for k in keys), f"{scope['name']} {stat}"
    assert set(monitor["areas"]) == {r["plr_id"] for r in dataset_rows}
    assert len(monitor["areas"]) == 542
    for pid, area in monitor["areas"].items():
        assert [c["id"] for c in area["claims"]] == AREA_CLAIM_IDS, pid


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)


def test_no_long_dash_in_any_monitor_text(monitor):
    """The page prints these strings verbatim: claims, labels, sources, licence."""
    for text in strings(monitor):
        assert "—" not in text and "–" not in text, f"long dash in: {text}"


def test_monitor_shape(monitor):
    assert [i["key"] for i in monitor["indicators"]] == [
        "pet14h", "t2m04h", "canopy_pct", "canopy_gap"]
    names = [s["name"] for s in monitor["scopes"]["bezirke"]]
    assert len(names) == 12 and names == sorted(names)
    assert monitor["hitzeviertel"]["origin"] == "reconstructed"


def test_berlin_scope_equals_stats(monitor):
    stats = json.loads((DATA_DIR / "stats.json").read_text(encoding="utf-8"))
    berlin = monitor["scopes"]["berlin"]
    assert berlin["population"] == stats["total_population"]
    assert berlin["pet14h_mean"] == stats["heat"]["berlin_pet14h_mean"]
    assert berlin["t2m04h_mean"] == stats["heat"]["berlin_t2m04h_mean"]
    assert berlin["canopy_pct_mean"] == stats["canopy"]["berlin_canopy_pct_mean"]
    assert berlin["pop_share_below_mark_pct"] == round(
        100 - stats["canopy"]["pop_share_canopy_30plus_pct"], 1)


def test_golden_numbers_monitor(monitor, dataset_rows):
    """Pinned to Umweltgerechtigkeit 2021/2022, MSS 2025, Klimamodell 2022 and
    Vegetationshöhen 2020. Fails loudly on a vintage change."""
    hv = monitor["hitzeviertel"]
    assert hv["count"] == 170
    assert hv["population"] == 1_268_316
    assert hv["pop_share_pct"] == 32.5
    assert hv["low_status_count"] == 37
    assert hv["low_status_population"] == 284_138
    assert hv["below_mark_count"] == 165
    neukoelln = next(s for s in monitor["scopes"]["bezirke"] if s["name"] == "Neukölln")
    assert neukoelln["hitzeviertel"] == 8
    plr_id = {r["plr_name"]: r["plr_id"] for r in dataset_rows}
    glasower = monitor["areas"][plr_id["Glasower Straße"]]
    assert glasower["hitzeviertel"] is True
    assert glasower["canopy_gap"] == 16.9
    assert glasower["rank"] == {"pet14h": 46, "t2m04h": 63, "canopy_pct": 45}
    assert monitor["areas"][plr_id["Allende II"]]["hitzeviertel"] is False
    berlin = monitor["scopes"]["berlin"]
    assert berlin["pet14h_mean"] == 35.22
    assert berlin["canopy_pct_mean"] == 24.67
    assert berlin["pop_share_below_mark_pct"] == 80.6
