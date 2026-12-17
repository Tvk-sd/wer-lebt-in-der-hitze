"""Stage 3: data for the Hitzeviertel-Monitor page.

Consumes ONLY site/data/lor_dataset.geojson and site/data/stats.json and
emits site/data/monitor.json: every number, rank, claim text and source the
monitor page shows. Berlin-wide values are read from stats.json, so each
number has one origin. Every "sources" list holds keys into the "sources"
registry (SRC in compute_stats.py).
"""

import json

from compute_stats import CANOPY_MARK, DATA_DIR, DISADVANTAGED, SRC, de, pop_weighted_mean

# Reconstructed, not official: a Planungsraum counts as Hitzeviertel when the
# Umweltgerechtigkeitsatlas rates its thermal load in this class.
HITZEVIERTEL_CLASS = "hoch"

MARK_DE = f"{CANOPY_MARK}-%-Marke"
NOT_OFFICIAL_DE = "Die amtliche Liste des Senats ist nicht eingebunden."
# The rule (Umweltgerechtigkeitsatlas) and the law that names it.
HV_SOURCES = ["uga", "kang"]

INDICATORS = [
    {"key": "pet14h", "label_de": "Hitze am Tag",
     "long_de": "Gefühlte Temperatur um 14 Uhr (PET), Modell",
     "unit": "°C", "decimals": 2, "worst": "high", "order_de": "heißeste zuerst",
     "sources": ["klima"]},
    {"key": "t2m04h", "label_de": "Hitze in der Nacht",
     "long_de": "Lufttemperatur um 4 Uhr, Modell",
     "unit": "°C", "decimals": 2, "worst": "high", "order_de": "wärmste zuerst",
     "sources": ["klima"]},
    {"key": "canopy_pct", "label_de": "Baumkronen",
     "long_de": "Baumkronenanteil (Vegetation ab 4 m)",
     "unit": "%", "decimals": 1, "worst": "low", "order_de": "geringster Anteil zuerst",
     "sources": ["veg"]},
    {"key": "canopy_gap", "label_de": f"Lücke zur {MARK_DE}",
     "long_de": f"Fehlende Prozentpunkte bis {CANOPY_MARK} % Baumkronen",
     "unit": "Pp", "decimals": 1, "worst": "high", "order_de": "größte Lücke zuerst",
     "sources": ["veg", "rule"]},
]
RANKED = ("pet14h", "t2m04h", "canopy_pct")
# Every number a scope publishes, with exactly the datasets behind it.
# Residents (ew) come from the MSS, and means and shares are weighted by them.
STAT_SOURCES = {
    "lors": ["lor"],
    "population": ["mss"],
    "hitzeviertel": HV_SOURCES,
    "pet14h_mean": ["klima", "mss"],
    "t2m04h_mean": ["klima", "mss"],
    "canopy_pct_mean": ["veg", "mss"],
    "pop_share_below_mark_pct": ["veg", "mss", "rule"],
}
SCOPE_SOURCES = list(dict.fromkeys(k for keys in STAT_SOURCES.values() for k in keys))


def is_hitzeviertel(r):
    return r["thermal_class"] == HITZEVIERTEL_CLASS


def canopy_gap(r):
    return round(max(0.0, CANOPY_MARK - r["canopy_pct"]), 1)


def ranks(rows, key, worst):
    """{plr_id: rank}, 1 = worst; ties broken by plr_id."""
    sign = -1 if worst == "high" else 1
    ordered = sorted(rows, key=lambda r: (sign * r[key], r["plr_id"]))
    return {r["plr_id"]: i for i, r in enumerate(ordered, start=1)}


def claim(claim_id, text_de, sources):
    return {"id": claim_id, "text_de": text_de, "sources": sources}


def bezirk_scope(name, group):
    population = sum(r["ew"] for r in group)
    below = sum(r["ew"] for r in group if r["canopy_pct"] < CANOPY_MARK)
    return {
        "name": name,
        "lors": len(group),
        "population": population,
        "hitzeviertel": sum(1 for r in group if is_hitzeviertel(r)),
        "pet14h_mean": pop_weighted_mean(group, "pet14h"),
        "t2m04h_mean": pop_weighted_mean(group, "t2m04h"),
        "canopy_pct_mean": pop_weighted_mean(group, "canopy_pct"),
        "pop_share_below_mark_pct": round(100 * below / population, 1),
        "sources": SCOPE_SOURCES,
        "stat_sources": STAT_SOURCES,
    }


def heat_claim(claim_id, subject_de, value, ind, rank, n):
    d, unit, mean = ind["decimals"], ind["unit"], ind["berlin_mean"]
    diff = round(value - mean, d)
    if diff == 0:
        comparison = f"Das entspricht dem Berliner Mittel von {de(mean, d)} {unit}."
    else:
        side = "über" if diff > 0 else "unter"
        comparison = (f"Das sind {de(abs(diff), d)} {unit} {side} dem Berliner Mittel "
                      f"von {de(mean, d)} {unit}.")
    return claim(claim_id, (
        f"{subject_de} beträgt im Modell {de(value, d)} {unit}. {comparison} "
        f"Rang {rank} von {de(n)}, {ind['order_de']}."
    ), ind["sources"])


def area_claims(r, ind, rank, n):
    if r["mss_status_index"] is None:
        status = "Der Planungsraum trägt keinen Sozialstatus (ohne Zuordnung)."
    else:
        status = f"Der Sozialstatus ist „{r['mss_status_class']}“."
    canopy, gap = ind["canopy_pct"], ind["canopy_gap"]
    if r["canopy_pct"] >= CANOPY_MARK:
        mark = f"Der Planungsraum erreicht die {MARK_DE} der 3-30-300-Regel."
    else:
        mark = (f"Bis zur {MARK_DE} der 3-30-300-Regel fehlen "
                f"{de(canopy_gap(r), gap['decimals'])} Prozentpunkte.")
    d = canopy["decimals"]
    place = f"{r['plr_name']} ({r['bez_name']})"
    if r["ew"] == 0:
        residents = f"{place} hat keine gemeldeten Einwohner:innen."
    else:
        residents = f"In {place} leben {de(r['ew'])} Einwohner:innen."
    return [
        claim("residents-status", f"{residents} {status}", ["lor", "mss"]),
        heat_claim("heat-day", "Die gefühlte Temperatur um 14 Uhr (PET)", r["pet14h"],
                   ind["pet14h"], rank["pet14h"], n),
        heat_claim("heat-night", "Die Lufttemperatur um 4 Uhr", r["t2m04h"],
                   ind["t2m04h"], rank["t2m04h"], n),
        claim("canopy", (
            f"Der Baumkronenanteil beträgt {de(r['canopy_pct'], d)} % "
            f"(Berliner Mittel {de(canopy['berlin_mean'])} %). {mark} "
            f"Rang {rank['canopy_pct']} von {de(n)}, {canopy['order_de']}."
        ), ["veg", "rule"]),
        claim("hitzeviertel", (
            f"Der Umweltgerechtigkeitsatlas stuft die thermische Belastung als "
            f"„{r['thermal_class']}“ ein. Nach dieser Rekonstruktion ist der Planungsraum "
            f"{'ein' if is_hitzeviertel(r) else 'kein'} Hitzeviertel. {NOT_OFFICIAL_DE}"
        ), HV_SOURCES),
    ]


def compute_monitor(rows, stats):
    """rows: property dicts from the LOR dataset; stats: stats.json content."""
    n = len(rows)
    berlin_mean = {
        "pet14h": stats["heat"]["berlin_pet14h_mean"],
        "t2m04h": stats["heat"]["berlin_t2m04h_mean"],
        "canopy_pct": stats["canopy"]["berlin_canopy_pct_mean"],
        "canopy_gap": None,
    }
    values = {
        "pet14h": [r["pet14h"] for r in rows],
        "t2m04h": [r["t2m04h"] for r in rows],
        "canopy_pct": [r["canopy_pct"] for r in rows],
        "canopy_gap": [canopy_gap(r) for r in rows],
    }
    indicators = [
        {**spec, "berlin_mean": berlin_mean[spec["key"]],
         "min": min(values[spec["key"]]), "max": max(values[spec["key"]])}
        for spec in INDICATORS
    ]
    ind = {i["key"]: i for i in indicators}
    rank = {key: ranks(rows, key, ind[key]["worst"]) for key in RANKED}

    hv = [r for r in rows if is_hitzeviertel(r)]
    hv_population = sum(r["ew"] for r in hv)
    low = [r for r in hv if r["mss_status_index"] in DISADVANTAGED]
    low_population = sum(r["ew"] for r in low)
    below = [r for r in hv if r["canopy_pct"] < CANOPY_MARK]
    hv_share = round(100 * hv_population / stats["total_population"], 1)

    areas = {}
    for r in rows:
        area_rank = {key: rank[key][r["plr_id"]] for key in RANKED}
        areas[r["plr_id"]] = {
            "hitzeviertel": is_hitzeviertel(r),
            "canopy_gap": canopy_gap(r),
            "rank": area_rank,
            "claims": area_claims(r, ind, area_rank, n),
        }

    bezirke = sorted({r["bez_name"] for r in rows})
    return {
        "sources": dict(SRC),
        "canopy_mark": CANOPY_MARK,
        "indicators": indicators,
        "scopes": {
            "berlin": {
                "name": "Berlin",
                "lors": stats["total_lors"],
                "population": stats["total_population"],
                "hitzeviertel": len(hv),
                "pet14h_mean": berlin_mean["pet14h"],
                "t2m04h_mean": berlin_mean["t2m04h"],
                "canopy_pct_mean": berlin_mean["canopy_pct"],
                "pop_share_below_mark_pct": round(
                    100 - stats["canopy"]["pop_share_canopy_30plus_pct"], 1
                ),
                "sources": SCOPE_SOURCES,
        "stat_sources": STAT_SOURCES,
            },
            "bezirke": [
                bezirk_scope(name, [r for r in rows if r["bez_name"] == name])
                for name in bezirke
            ],
        },
        "hitzeviertel": {
            "origin": "reconstructed",
            "definition_de": (
                "Die Markierung „Hitzeviertel“ ist rekonstruiert, nicht amtlich. Nach "
                "§ 2 Nr. 4 KAnGBln sind Hitzeviertel „mindestens die Planungsräume, die der "
                "Senat mit dem Umweltgerechtigkeitsatlas des Jahres 2021/22 als thermisch "
                "hoch belastete Planungsräume eingestuft hat“. Als Hitzeviertel gilt hier "
                "deshalb ein Planungsraum, den der Umweltgerechtigkeitsatlas 2021/2022 beim "
                "Kernindikator Thermische Belastung als "
                f"„{HITZEVIERTEL_CLASS}“ einstuft. {NOT_OFFICIAL_DE}"
            ),
            "count": len(hv),
            "population": hv_population,
            "pop_share_pct": hv_share,
            "low_status_count": len(low),
            "low_status_population": low_population,
            "below_mark_count": len(below),
            "claims": [
                claim("hv-count", (
                    f"{de(len(hv))} der {de(n)} Planungsräume stuft der "
                    f"Umweltgerechtigkeitsatlas als thermisch hoch belastet ein. Dort leben "
                    f"{de(hv_population)} Menschen, {de(hv_share, 1)} % der Berliner:innen."
                ), [*HV_SOURCES, "mss", "lor"]),
                claim("hv-low-status", (
                    f"{de(len(low))} dieser Planungsräume haben einen niedrigen oder sehr "
                    f"niedrigen Sozialstatus. Dort leben {de(low_population)} Menschen. "
                    "Weil § 5 Abs. 2 KAnGBln nach dem Gesamtindex des MSS 2023 priorisiert "
                    "und dieser Datensatz das MSS 2025 nutzt, ist die Zahl eine Näherung."
                ), [*HV_SOURCES, "mss"]),
                claim("hv-canopy", (
                    f"{de(len(below))} der {de(len(hv))} Planungsräume liegen unter der "
                    f"{CANOPY_MARK}-%-Baumkronen-Marke der 3-30-300-Regel."
                ), [*HV_SOURCES, "veg", "rule"]),
            ],
            "sources": HV_SOURCES,
        },
        "areas": areas,
    }


def main():
    dataset = json.loads((DATA_DIR / "lor_dataset.geojson").read_text(encoding="utf-8"))
    stats = json.loads((DATA_DIR / "stats.json").read_text(encoding="utf-8"))
    rows = [f["properties"] for f in dataset["features"]]
    meta = dataset["metadata"]
    monitor = {
        # The page prints no long dashes; the licence name keeps its words.
        "meta": {"generated": meta["generated"],
                 "license": meta["license"].replace(" – ", ", ")},
        **compute_monitor(rows, stats),
    }
    out = DATA_DIR / "monitor.json"
    out.write_text(
        json.dumps(monitor, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    print(f"Wrote {out} ({out.stat().st_size / 1e3:.0f} kB)")
    print(monitor["hitzeviertel"]["claims"][0]["text_de"])


if __name__ == "__main__":
    main()
