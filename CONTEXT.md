# CONTEXT — Wer lebt in der Hitze? / Cooling Island Finder

Domain glossary for this repo. Use these terms exactly as defined — in code, issues, tests, findings, and narrative copy. Where a term has tempting synonyms, the gloss says which to avoid and why.

## Spatial units

**LOR / Planungsraum** — Berlin's "Lebensweltlich orientierte Räume" planning units, version 01.01.2021; exactly **542** Planungsräume. The study's unit of analysis. *Not* Bezirk (only 12 — averages wash out the signal; decision made explicitly against "income per Bezirk"), *not* Kiez (colloquial, undefined). Key: `plr_id`.

**Block / ISU-Blockfläche** — the ~30–58k block(part) polygons the Umweltatlas products are delivered on (key: `schl5`/`schluessel`). Finer than LOR; aggregated up via area-weighted means. Block level is where heat inequality actually lives ("below the averages") — the premise of chapter two.

## Social dimension

**Sozialstatus / MSS status index** — `si_n` from Monitoring Soziale Stadtentwicklung 2025: 1 hoch, 2 mittel, 3 niedrig, 4 sehr niedrig. The official vulnerability metric. **Do not** paraphrase as "income" or "arm/reich" — MSS is a composite (unemployment, transfer benefits, child poverty). Say "Planungsräume mit niedrigem Sozialstatus", not "arme Viertel".

**ohne Zuordnung / unassigned** — 7 of 542 LORs carry no status (6 under 300 residents, 1 statistical outlier; `kom != "gültig"`, `mss_valid = false`). Kept in the dataset, excluded from status comparisons, always disclosed.

**bevölkerungsgewichtet / population-weighted** — the default aggregation for all published means: weighted by `ew` (residents), because the study asks who *lives* in the heat, not which *area* is hot. State the weighting when reporting means.

## Heat

**PET 14 Uhr (`pet14h`)** — Physiologically Equivalent Temperature at 14:00, the **daytime felt heat stress**. Radiation-driven: peaks include open suburban areas, so high PET ≠ "urban heat island". German label: "Hitzebelastung am Tag" / "gefühlte Temperatur".

**Lufttemperatur 4 Uhr (`t2m04h`)** — air temperature at 04:00, the **nighttime heat island** signal ("nächtliche Wärmeinsel"). This is the canonical UHI metric; use it for center-vs-edge claims. Never mix the two: day and night tell different stories.

**Modellierter autochthoner Sommertag** — all heat values come from a FITNAH 3D simulation (10×10 m, 2022 city structure) of an *average cloudless, low-wind, high-pressure summer day* — **not a measured date**. Phrase findings as structural ("an jedem wolkenlosen Sommertag"), never as event reporting ("während der Hitzewelle 2022").

## Green

**Baumkronen / canopy (`canopy_pct`)** — vegetation **≥ 4 m** height (Vegetationshöhen 2020, 1×1m raster, values in decimeters; threshold `CANOPY_MIN_HEIGHT_M` in `pipeline/canopy_layer.py`), as share of *total* LOR area incl. water and sealed surfaces. This is the protection metric and the policy lever.

**Vegetationsanteil (`veg_pct`)** — any-height vegetation share, incl. grass (>⅓ of Berlin's vegetated area is under 1 m). Context only. **Never** present `veg_pct` as canopy — conflating them was explicitly rejected (that's why the block product wasn't used).

**3-30-300-Regel** — Konijnendijk (2022), Journal of Forestry Research: 3 visible trees, 30% canopy, green space within 300 m. The study uses the **30** component as its external benchmark. Cite the primary reference, not secondary articles.

**Kühle Insel / Kühlinsel / cooling island** — BaumEntscheid commitment (1,000 cooling islands, ~300k trees). Legal definition in § 2 Nr. 6 KAnGBln: a public micro-site of 30 m² to 0.3 ha, at least 80 % fully unsealed, with high green volume that gives enough shade, and seating. Chapter two — the **Cooling Island Finder** — answers where they should go. In chapter one it appears only as the closing question.

## Policy frame (Hitzeviertel-Monitor)

**KAnGBln** — Berliner Klimaanpassungsgesetz of 7 November 2025 (GVBl. Berlin 2025 S. 542), in force since 21 November 2025. The law the monitor reads the dataset against. Cite the gazette, not press coverage.

**Hitzeviertel** — legal term of § 2 Nr. 4 KAnGBln: *at least* the Planungsräume that the Umweltgerechtigkeitsatlas 2021/22 rates as thermally highly burdened. The only place where "Viertel" is allowed; it always means whole Planungsräume. § 3 obliges the Senate to designate them by decision within one year.

**rekonstruiert, nicht amtlich / reconstructed** — the monitor's Hitzeviertel flag is derived by us from the open Umweltgerechtigkeit layer (`thermal_class == "hoch"`, 170 Planungsräume), not taken from the Senate's designation, which is not available as open data. Every surface that shows the flag carries this label. `monitor.json` states it as `hitzeviertel.origin = "reconstructed"`. Never write "die 170 Hitzeviertel des Senats".

**Thermische Belastung (`thermal_class`)** — Kernindikator of the Umweltgerechtigkeitsatlas 2021/2022 per Planungsraum: `gering`, `mittel`, `hoch`. A classification by SenStadt, joined as is (`pipeline/thermal_layer.py`). It is a different product from the Klimamodell values `pet14h`/`t2m04h`: do not explain one with the other.

**Erste Welle / first wave** — § 5 Abs. 2 KAnGBln: Hitzeviertel with status "sehr niedrig bis niedrig" in the MSS **2023** Gesamtindex are redesigned first. The dataset carries MSS **2025**, so any count of first-wave areas from it is an approximation and says so.

## Editorial & methodology vocabulary

**Befund / finding** — a concrete, named, sourced fact ("3,3 % in Helle Mitte, 75,6 % in Allende II"). Findings carry the narrative.

**Einordnung / insight** — interpretation layered on findings ("Die Hitze ist geteilt, der Schutz nicht"). Never publish an insight whose numbers aren't in a finding or stat.

**Claim-level attribution** — every published claim carries its own `sources` list (dataset, provider, vintage, license; generated in `compute_stats.py`, test-enforced). See ADR 0001. Sibling rule: **no hardcoded numbers** — the page renders only `stats.json`/dataset values.

**Golden numbers** — vintage-pinned test assertions (e.g. 723,172; 19.4%). Deliberately brittle: a new data vintage must break tests and force a conscious republication decision.

## Pipeline stages (architecture vocabulary)

**dataset → stats → story / monitor**: `build_dataset.py` joins everything into one 542-row artifact (`site/data/lor_dataset.{geojson,csv}`); `compute_stats.py` derives all published numbers and texts (`stats.json`); the static site renders only those artifacts. Heavy per-layer aggregations (`heat_layer.py`, `canopy_layer.py`) are **interim** steps cached in `data/interim/` (committed) from raw downloads in `data/raw/` (gitignored). A fourth stage, `compute_monitor.py`, derives `site/data/monitor.json` from the dataset and `stats.json`: per-area ranks and claim sentences, Bezirk scopes and the Hitzeviertel block, each with source keys into one registry. The monitor page (`site/monitor/`) renders only that file and the dataset.

## Design system

**Sonnenstand** — the monitor's design system. `design/tokens.json` is the single source; `design/build_tokens.py` generates `site/design/tokens.css`; `site/design/components.css` holds the `ss-` component classes. Stylesheets use tokens only (test-enforced: no hex literals, no font names). Usage rules live in the design system reference, not in code comments.
