"""Thermal-load class per Planungsraum from the Umweltgerechtigkeitsatlas
2021/2022 (Kernindikator Thermische Belastung).

SenStadt publishes the class directly per Planungsraum, so no geometry work
is needed: one WFS request, attributes only. The layer carries one extra
feature without a Planungsraum key (an uninhabited area); it is skipped.

Output: data/interim/thermal_by_lor.json, merged into the dataset by
build_dataset.py.
"""

import json
import urllib.request
from pathlib import Path

USER_AGENT = "wer-lebt-in-der-hitze/0.1 (open data study)"
INTERIM_DIR = Path(__file__).resolve().parent.parent / "data" / "interim"

THERMAL_WFS = (
    "https://gdi.berlin.de/services/wfs/ua_umweltgerechtigkeit_2021"
    "?service=WFS&version=2.0.0&request=GetFeature"
    "&typeNames=ua_umweltgerechtigkeit_2021:e_09_01_4UGbioklima2021"
    "&propertyName=plr,kategorie&outputFormat=application/json"
)


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def parse_thermal(fc):
    """{plr_id: {"thermal_class": kategorie}} from the WFS FeatureCollection,
    skipping features without a Planungsraum key."""
    by_lor = {
        f["properties"]["plr"]: {"thermal_class": f["properties"]["kategorie"]}
        for f in fc["features"]
        if f["properties"].get("plr") is not None
    }
    return dict(sorted(by_lor.items()))


def main():
    print("Fetching Umweltgerechtigkeit 2021/2022 thermal load …")
    fc = fetch_json(THERMAL_WFS)
    by_lor = parse_thermal(fc)
    print(f"  {len(fc['features'])} features, {len(by_lor)} with a Planungsraum key")
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    out = INTERIM_DIR / "thermal_by_lor.json"
    payload = {
        "source": (
            "Geoportal Berlin, WFS ua_umweltgerechtigkeit_2021 "
            "(Umweltgerechtigkeit 2021/2022, Kernindikator Thermische Belastung)"
        ),
        "method": (
            "published class per Planungsraum (gering/mittel/hoch), no geometry work; "
            "feature without Planungsraum key (uninhabited area) skipped"
        ),
        "by_lor": by_lor,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
