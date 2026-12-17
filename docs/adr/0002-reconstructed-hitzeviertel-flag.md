# ADR 0002: Ship a reconstructed Hitzeviertel flag, labelled as such

**Status:** accepted (2026-12-17)
**Context:** Hitzeviertel-Monitor (`site/monitor/`, `pipeline/compute_monitor.py`).

## Context

The Berliner Klimaanpassungsgesetz (KAnGBln, GVBl. Berlin 2025 S. 542) defines
Hitzeviertel in § 2 Nr. 4 as at least the Planungsräume that the
Umweltgerechtigkeitsatlas 2021/22 rates as thermally highly burdened. § 3
obliges the Senate to designate them by a published decision. That decision is
not available to us as open data. The underlying classification is: the
Umweltatlas layer "Umweltgerechtigkeit 2021/2022, Kernindikator Thermische
Belastung" rates 170 of 542 Planungsräume as "hoch".

The Hitzeviertel-Monitor needs the flag to be useful. Waiting for an official
machine-readable list would block the product on a file we do not control.

## Decision

1. The pipeline joins the thermal-load class per Planungsraum
   (`pipeline/thermal_layer.py`, column `thermal_class`).
2. `compute_monitor.py` flags `thermal_class == "hoch"` as Hitzeviertel and
   states the origin in the artifact: `hitzeviertel.origin = "reconstructed"`,
   with a `definition_de` that quotes the legal rule and says the Senate's list
   is not included.
3. Every surface that shows the flag (table, profile, brief, map) carries
   "rekonstruiert, nicht amtlich".
4. The count is a golden number (170). A new atlas vintage or a different
   official list must break the test and force a conscious decision.
5. Claims about the first wave (§ 5 Abs. 2) say that the law names MSS 2023
   while the dataset carries MSS 2025.

## Consequences

- The law says "mindestens": the Senate may designate more areas than the
  atlas class. The reconstructed set is a lower bound by the letter of the law,
  and we do not claim identity with the official list.
- When the official list is published as data, it replaces the reconstruction
  in one place (`compute_monitor.py`), `origin` changes to `"official"`, and the
  label disappears from the page because the page renders it from `origin`.
- Both sources travel with every Hitzeviertel claim: the atlas layer (`uga`)
  and the law (`kang`), per ADR 0001.
