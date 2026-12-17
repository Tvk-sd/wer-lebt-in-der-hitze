"use strict";

/* Every number, rank, claim and source label on this page comes from
   monitor.json or the GeoJSON properties. The page formats and arranges,
   it never computes a published statistic. */
const DATA_BASE = "../data/";

const VIEWS = ["tabelle", "karte"];
const MAP_KEYS = ["pet14h", "t2m04h", "canopy_pct"];
const RAMP = { pet14h: "heat", t2m04h: "heat", canopy_pct: "canopy" };
const CLASS_COUNT = 5;
const LOW_STATUS = [3, 4]; // MSS status index: niedrig, sehr niedrig

let M; // monitor.json
let AREAS; // one record per Planungsraum: GeoJSON properties joined with monitor.areas
let BY_ID;
let IND; // indicators by key
let CLASSES; // quantile classes per map indicator
let MAP; // { svg, paths: Map<id, path>, outlines }
let opener = null;

const state = {
  view: "tabelle", bez: "", q: "", low: false, below: false, hv: false,
  metric: "pet14h", sortKey: "pet14h", sortDir: -1, sel: null,
};

const $ = (id) => document.getElementById(id);
const SVG_TAGS = new Set(["svg", "path", "g"]);

function h(tag, attrs, ...kids) {
  const el = SVG_TAGS.has(tag)
    ? document.createElementNS("http://www.w3.org/2000/svg", tag)
    : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v == null) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid != null && kid !== false) el.append(kid.nodeType ? kid : String(kid));
  }
  return el;
}

/* ---------- formatting ---------- */

const fmt = (v, d) => (d == null
  ? v.toLocaleString("de-DE")
  : v.toLocaleString("de-DE", { minimumFractionDigits: d, maximumFractionDigits: d }));
const withUnit = (text, unit) => `${text}\u00a0${unit}`;
const fmtInd = (key, v) => withUnit(fmt(v, IND[key].decimals), IND[key].unit);
const fmtDate = (iso) => iso.split("-").reverse().join(".");
const rankText = (a, key) => `Rang ${fmt(a.rank[key])} von ${fmt(AREAS.length)}, ${IND[key].order_de}`;
const position = (key, v) => (v - IND[key].min) / (IND[key].max - IND[key].min);
const reconstructed = () => M.hitzeviertel.origin === "reconstructed";

function cite(keys) {
  return h("ul", { class: "ss-cite t-label-sm" }, keys.map((k) => h("li", {}, M.sources[k])));
}
function sourcesToggle(keys) {
  return h("details", { class: "ss-sources t-label-sm" }, h("summary", {}, "Quellen"), cite(keys));
}
const citeText = (keys) => "Quellen: " + keys.map((k) => M.sources[k]).join("; ");

/* ---------- data ---------- */

async function load() {
  const get = (name) => fetch(DATA_BASE + name).then((r) => {
    if (!r.ok) throw new Error(`${name}: ${r.status}`);
    return r.json();
  });
  const [monitor, geo] = await Promise.all([get("monitor.json"), get("lor_dataset.geojson")]);
  M = monitor;
  IND = Object.fromEntries(M.indicators.map((i) => [i.key, i]));
  AREAS = geo.features.map((f) => {
    const p = f.properties;
    const a = M.areas[p.plr_id];
    return {
      id: p.plr_id, name: p.plr_name, bzr: p.bzr_name, bez: p.bez_name, ew: p.ew,
      statusIndex: p.mss_status_index, statusClass: p.mss_status_class,
      v: { pet14h: p.pet14h, t2m04h: p.t2m04h, canopy_pct: p.canopy_pct, canopy_gap: a.canopy_gap },
      hv: a.hitzeviertel, rank: a.rank, claims: a.claims, geometry: f.geometry,
    };
  });
  BY_ID = new Map(AREAS.map((a) => [a.id, a]));
  CLASSES = Object.fromEntries(MAP_KEYS.map((key) => [key, quantiles(key)]));
}

/* Presentation only: 5 classes with about equal numbers of Planungsräume.
   A value equal to a break goes to the upper class. */
function quantiles(key) {
  const values = AREAS.map((a) => a.v[key]).sort((x, y) => x - y);
  const breaks = Array.from({ length: CLASS_COUNT - 1 },
    (_, i) => values[Math.floor(((i + 1) * values.length) / CLASS_COUNT)]);
  const classOf = (v) => breaks.filter((b) => v >= b).length;
  const bounds = Array.from({ length: CLASS_COUNT }, () => [Infinity, -Infinity]);
  for (const v of values) {
    const b = bounds[classOf(v)];
    b[0] = Math.min(b[0], v);
    b[1] = Math.max(b[1], v);
  }
  return { classOf, bounds };
}

const FILTERS = {
  low: (a) => LOW_STATUS.includes(a.statusIndex),
  below: (a) => a.v.canopy_pct < M.canopy_mark,
  hv: (a) => a.hv,
};

function visible() {
  const q = state.q.trim().toLocaleLowerCase("de");
  return AREAS.filter((a) => (!state.bez || a.bez === state.bez)
    && Object.keys(FILTERS).every((k) => !state[k] || FILTERS[k](a))
    && (!q || a.name.toLocaleLowerCase("de").includes(q)
      || a.bzr.toLocaleLowerCase("de").includes(q)));
}

const scope = () => (state.bez
  ? M.scopes.bezirke.find((s) => s.name === state.bez)
  : M.scopes.berlin);

/* ---------- summary ---------- */

function gauge(key, v, ref, label) {
  const style = `--value:${position(key, v).toFixed(4)}`
    + (ref == null ? "" : `;--ref:${position(key, ref).toFixed(4)}`);
  const ind = IND[key];
  const range = `Skala von ${fmtInd(key, ind.min)} bis ${fmtInd(key, ind.max)}`;
  const refText = ref == null ? "" : `, Berliner Mittel ${fmtInd(key, ref)}`;
  return h("span", {
    class: "ss-gauge" + (ref == null ? "" : " ss-gauge--ref"),
    style, role: "img", "aria-label": `${label} ${fmtInd(key, v)}${refText}, ${range}`,
  });
}

function stat(label, sub, value, gaugeEl) {
  return h("div", { class: "ss-stat mon-stat" },
    h("div", { class: "ss-stat-body" },
      h("p", { class: "t-label" }, label),
      h("p", { class: "t-label-sm ss-muted" }, sub),
      h("p", { class: "t-value-lg" }, value)),
    gaugeEl);
}

/* One disclosure for the whole summary, still one source list per figure. */
function summarySources(rows) {
  return h("details", { class: "ss-sources t-label-sm" },
    h("summary", {}, "Quellen dieser Zahlen"),
    h("dl", { class: "mon-srclist" },
      rows.map(([label, keys]) => [h("dt", {}, label), h("dd", {}, cite(keys))])));
}

function renderSummary() {
  const s = scope();
  const src = s.stat_sources;
  const means = [["pet14h", "pet14h_mean"], ["t2m04h", "t2m04h_mean"], ["canopy_pct", "canopy_pct_mean"]];
  const hv = M.hitzeviertel;
  $("summary").replaceChildren(
    h("div", { class: "mon-hero" },
      h("p", { class: "t-label" }, `Hitzeviertel in ${s.name}`),
      h("p", { class: "t-label-sm ss-muted" },
        reconstructed() ? "Planungsräume, rekonstruiert, nicht amtlich" : "Planungsräume"),
      h("p", { class: "t-display mon-hero-num" }, fmt(s.hitzeviertel),
        h("span", { class: "t-value-md ss-muted" }, `von ${fmt(s.lors)}`))),
    h("div", { class: "mon-stats" },
      h("p", { class: "t-label-sm ss-muted mon-stats-note" },
        `${s.name}, Mittelwerte nach Einwohner:innen gewichtet`),
      stat("Einwohner:innen", "Summe der Planungsräume", fmt(s.population), null),
      means.map(([key, field]) => stat(IND[key].label_de, IND[key].long_de, fmtInd(key, s[field]),
        gauge(key, s[field], null, `Mittel ${IND[key].label_de}`)))),
    h("div", { class: "mon-share" },
      h("p", { class: "t-label" },
        `Einwohner:innen in Planungsräumen unter ${fmt(M.canopy_mark)} % Baumkronen`),
      h("div", {
        class: "ss-meter", style: `--value:${s.pop_share_below_mark_pct / 100}`,
        role: "img", "aria-label": `${fmt(s.pop_share_below_mark_pct)} Prozent der Einwohner:innen in ${s.name}`,
      }, h("span", { class: "t-value-md", "aria-hidden": "true" }, withUnit(fmt(s.pop_share_below_mark_pct), "%")))),
    h("div", { class: "mon-notes" },
      summarySources([
        ["Hitzeviertel und Planungsräume", [...new Set([...src.hitzeviertel, ...src.lors])]],
        ["Einwohner:innen", src.population],
        ...means.map(([key, field]) => [IND[key].label_de, src[field]]),
        [`Unter ${fmt(M.canopy_mark)} % Baumkronen`, src.pop_share_below_mark_pct],
      ]),
      h("details", { class: "mon-def" },
      h("summary", { class: "t-label" }, "Was heißt Hitzeviertel hier?"),
      h("div", { class: "mon-claims" },
        h("p", { class: "t-body" }, hv.definition_de), cite(hv.sources),
        h("p", { class: "t-label mon-def-sub" }, "Berlin insgesamt"),
        hv.claims.map((c) => [h("p", { class: "t-body" }, c.text_de), cite(c.sources)])))));
}

/* ---------- table ---------- */

function columns() {
  const indCols = M.indicators.map((ind) => ({
    key: ind.key, label: ind.label_de, unit: ind.unit, num: true,
    dir: ind.worst === "high" ? -1 : 1, get: (a) => a.v[ind.key],
    cell: (a) => (ind.key === "canopy_gap" && a.v.canopy_gap === 0
      ? "erreicht" : fmt(a.v[ind.key], ind.decimals)),
  }));
  return [
    { key: "name", label: "Planungsraum", dir: 1, get: (a) => a.name, cell: nameCell },
    { key: "ew", label: "Einwohner:innen", num: true, dir: -1, get: (a) => a.ew, cell: (a) => fmt(a.ew) },
    ...indCols,
    { key: "status", label: "Sozialstatus", dir: -1, get: (a) => a.statusIndex, cell: (a) => a.statusClass },
    {
      key: "hv", label: "Hitzeviertel", unit: reconstructed() ? "rekonstruiert" : null,
      dir: -1, get: (a) => (a.hv ? 1 : 0), cell: flagCell,
    },
  ];
}

function nameCell(a) {
  return [
    h("button", { type: "button", class: "mon-open t-body-sm", "data-id": a.id }, a.name),
    h("span", { class: "t-body-sm ss-muted mon-sub" }, a.bez),
  ];
}

function flagCell(a) {
  return a.hv ? h("span", { class: "ss-key t-body-sm" }, h("span", { class: "ss-dot ss-dot--scarlet" }), "Hitzeviertel") : "";
}

function sortRows(list, col) {
  const dir = state.sortDir;
  return [...list].sort((x, y) => {
    const a = col.get(x);
    const b = col.get(y);
    if (a == null || b == null) return (a == null) - (b == null);
    const c = typeof a === "string" ? a.localeCompare(b, "de") : a - b;
    return dir * c || x.name.localeCompare(y.name, "de");
  });
}

function renderTable(list) {
  const cols = columns();
  const col = cols.find((c) => c.key === state.sortKey);
  const head = h("tr", {}, cols.map((c) => h("th", {
    scope: "col", class: c.num ? "ss-num" : null,
    "aria-sort": c.key === state.sortKey ? (state.sortDir < 0 ? "descending" : "ascending") : null,
  }, h("button", {
    type: "button", class: "t-label",
    onclick: () => setState({
      sortKey: c.key, sortDir: c.key === state.sortKey ? -state.sortDir : c.dir,
    }),
  }, c.label), c.unit ? h("span", { class: "t-label-sm ss-muted mon-unit" }, c.unit) : null)));
  const body = h("tbody", {}, sortRows(list, col).map((a) => h("tr", { "data-id": a.id },
    cols.map((c) => h("td", { class: c.num ? "ss-num t-data" : "t-body-sm" }, c.cell(a))))));
  body.addEventListener("click", (ev) => {
    const row = ev.target.closest("tr[data-id]");
    if (row) openSheet(row.dataset.id, row.querySelector(".mon-open"));
  });
  return h("div", {
    class: "mon-table-wrap", role: "region", tabindex: "0",
    "aria-label": "Tabelle der Planungsräume, waagerecht scrollbar",
  }, h("table", { class: "ss-table" },
    h("caption", { class: "mon-vh" }, "Planungsräume der Auswahl. Spaltenkopf sortiert, Name öffnet das Profil."),
    h("thead", {}, head), body));
}

/* ---------- map ---------- */

function buildMap() {
  const rings = (g) => (g.type === "Polygon" ? g.coordinates : g.coordinates.flat());
  let minLon = Infinity; let maxLon = -Infinity; let minLat = Infinity; let maxLat = -Infinity;
  for (const a of AREAS) {
    for (const r of rings(a.geometry)) {
      for (const [lon, lat] of r) {
        minLon = Math.min(minLon, lon); maxLon = Math.max(maxLon, lon);
        minLat = Math.min(minLat, lat); maxLat = Math.max(maxLat, lat);
      }
    }
  }
  const kx = Math.cos((((minLat + maxLat) / 2) * Math.PI) / 180);
  const W = 1000;
  const s = W / ((maxLon - minLon) * kx);
  const H = Math.round((maxLat - minLat) * s);
  const svg = h("svg", { viewBox: `0 0 ${W} ${H}`, class: "mon-map-svg", role: "group" });
  const paths = new Map();
  const shapes = h("g", {});
  for (const a of AREAS) {
    const d = rings(a.geometry).map((r) => "M" + r.map(([lon, lat]) =>
      `${((lon - minLon) * kx * s).toFixed(1)} ${((maxLat - lat) * s).toFixed(1)}`).join("L") + "Z").join("");
    const p = h("path", { d, "data-id": a.id, tabindex: "-1" });
    paths.set(a.id, p);
    shapes.append(p);
  }
  const outlines = h("g", { class: "mon-outlines", "aria-hidden": "true" });
  svg.append(shapes, outlines);

  const areaOf = (ev) => BY_ID.get(ev.target.closest?.("path[data-id]")?.dataset.id);
  svg.addEventListener("pointermove", (ev) => {
    const a = areaOf(ev);
    if (a) showTip(a, ev.clientX, ev.clientY); else hideTip();
  });
  svg.addEventListener("pointerleave", hideTip);
  svg.addEventListener("click", (ev) => {
    const a = areaOf(ev);
    if (a) openSheet(a.id, paths.get(a.id));
  });
  svg.addEventListener("focusin", (ev) => {
    const a = areaOf(ev);
    if (!a) return;
    const r = ev.target.getBoundingClientRect();
    showTip(a, r.left + r.width / 2, r.top + r.height / 2);
  });
  svg.addEventListener("focusout", hideTip);
  svg.addEventListener("keydown", (ev) => {
    const a = areaOf(ev);
    if (!a) return;
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault();
      openSheet(a.id, paths.get(a.id));
      return;
    }
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[ev.key];
    if (!step) return;
    ev.preventDefault();
    const ring = [...paths.values()].filter((p) => p.classList.contains("is-in"));
    const next = ring[(ring.indexOf(ev.target) + step + ring.length) % ring.length];
    if (next) moveFocus(next);
  });
  return { svg, paths, outlines };
}

function moveFocus(path) {
  for (const p of MAP.paths.values()) p.setAttribute("tabindex", "-1");
  path.setAttribute("tabindex", "0");
  path.focus();
}

function updateMap(list) {
  const key = state.metric;
  const ramp = RAMP[key];
  const inView = new Set(list.map((a) => a.id));
  let first = null;
  MAP.outlines.replaceChildren();
  for (const a of AREAS) {
    const p = MAP.paths.get(a.id);
    const on = inView.has(a.id);
    p.setAttribute("class", on ? `is-in q-${ramp}-${CLASSES[key].classOf(a.v[key]) + 1}` : "is-out");
    p.setAttribute("tabindex", "-1");
    if (on) {
      p.setAttribute("role", "button");
      p.setAttribute("aria-label", `${a.name}, ${a.bez}: ${fmtInd(key, a.v[key])}`);
      first = first || p;
      if (state.hv && a.hv) MAP.outlines.append(h("path", { d: p.getAttribute("d") }));
    } else {
      p.removeAttribute("role");
      p.removeAttribute("aria-label");
    }
  }
  if (first) first.setAttribute("tabindex", "0");
  MAP.svg.setAttribute("aria-label",
    `Karte der Planungsräume nach ${IND[key].label_de}. Pfeiltasten wechseln den Planungsraum, Eingabe öffnet das Profil.`);
}

function legend() {
  const key = state.metric;
  const ind = IND[key];
  const ramp = RAMP[key];
  const showHv = state.hv;
  return h("div", { class: "mon-legend-box" },
    h("p", { class: "t-label" }, ind.label_de),
    h("p", { class: "t-label-sm ss-muted" }, withUnit(ind.long_de + ", in", ind.unit)),
    h("p", { class: "t-label-sm ss-muted" },
      `${fmt(CLASS_COUNT)} Klassen mit je etwa gleich vielen der ${fmt(AREAS.length)} Planungsräume`),
    h("ul", { class: "mon-legend-list" },
      CLASSES[key].bounds.map(([lo, hi], i) => h("li", { class: "ss-key" },
        h("span", { class: `mon-swatch q-${ramp}-${i + 1}` }),
        h("span", { class: "t-data" }, `${fmt(lo, ind.decimals)} bis ${fmtInd(key, hi)}`))).reverse(),
      h("li", { class: "ss-key" }, h("span", { class: "mon-swatch is-out" }),
        h("span", { class: "t-body-sm" }, "nicht in der Auswahl")),
      showHv ? h("li", { class: "ss-key" }, h("span", { class: "mon-swatch is-hv" }),
        h("span", { class: "t-body-sm" }, reconstructed() ? "Hitzeviertel, rekonstruiert, nicht amtlich" : "Hitzeviertel")) : null),
    cite(showHv ? [...new Set([...ind.sources, ...M.hitzeviertel.sources])] : ind.sources));
}

function renderMap(list) {
  MAP = MAP || buildMap();
  updateMap(list);
  const switcher = h("div", { class: "mon-switch" },
    h("span", { class: "t-label-sm ss-muted", id: "map-switch" }, "Karte färben nach"),
    h("div", { class: "mon-chips", role: "group", "aria-labelledby": "map-switch" },
      MAP_KEYS.map((k) => h("button", {
        type: "button", class: "ss-chip t-label-sm", "aria-pressed": String(state.metric === k),
        onclick: () => setState({ metric: k }),
      }, IND[k].label_de))));
  return h("div", { class: "mon-map" },
    switcher,
    h("div", { class: "mon-map-grid" }, h("div", { class: "mon-map-frame" }, MAP.svg), legend()));
}

/* ---------- tooltip ---------- */

function showTip(a, x, y) {
  const tip = $("tip");
  tip.replaceChildren(
    h("p", { class: "t-body-sm mon-tip-name" }, a.name),
    h("p", { class: "t-label-sm" }, a.bez),
    h("p", { class: "t-value-md" }, fmtInd(state.metric, a.v[state.metric])));
  tip.hidden = false;
  const left = Math.min(x + 14, innerWidth - tip.offsetWidth - 8);
  const top = Math.min(y + 14, innerHeight - tip.offsetHeight - 8);
  tip.style.left = `${Math.max(8, left)}px`;
  tip.style.top = `${Math.max(8, top)}px`;
}
function hideTip() {
  $("tip").hidden = true;
}

/* ---------- results ---------- */

function renderResults() {
  const list = visible();
  $("count").textContent = `${fmt(list.length)} von ${fmt(AREAS.length)} Planungsräumen`;
  for (const a of document.querySelectorAll(".ss-tabs a")) {
    if (a.dataset.view === state.view) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  for (const k of Object.keys(FILTERS)) $(`f-${k}`).setAttribute("aria-pressed", String(state[k]));
  hideTip();
  if (!list.length) {
    $("view").replaceChildren(h("div", { class: "mon-empty" },
      h("p", { class: "t-body" }, "Kein Planungsraum passt zu dieser Auswahl."),
      h("button", { type: "button", class: "ss-btn ss-btn--secondary t-body-sm", onclick: resetFilters },
        "Filter zurücksetzen")));
    return;
  }
  $("view").replaceChildren(state.view === "karte" ? renderMap(list) : renderTable(list));
}

function resetFilters() {
  $("f-bez").value = "";
  $("f-q").value = "";
  setState({ bez: "", q: "", low: false, below: false, hv: false });
  renderSummary();
  $("f-bez").focus();
}

function setState(patch) {
  Object.assign(state, patch);
  renderResults();
}

/* ---------- profile sheet ---------- */

function indicatorStat(a, ind) {
  const ranked = a.rank[ind.key] != null;
  const value = ind.key === "canopy_gap" && a.v.canopy_gap === 0
    ? "erreicht" : fmtInd(ind.key, a.v[ind.key]);
  return h("div", { class: "ss-stat" },
    h("div", { class: "ss-stat-body" },
      h("p", { class: "t-label" }, ind.label_de),
      h("p", { class: "t-value-md" }, value),
      h("p", { class: "t-label-sm ss-muted" }, ranked ? rankText(a, ind.key) : ind.long_de)),
    ranked ? gauge(ind.key, a.v[ind.key], ind.berlin_mean, ind.label_de) : null);
}

function canopyMeter(a) {
  const mark = M.canopy_mark;
  return h("div", { class: "mon-canopy" },
    h("p", { class: "t-label" }, `Baumkronen und ${fmt(mark)}-%-Marke`),
    h("div", {
      class: "ss-meter ss-meter--sm", style: `--value:${a.v.canopy_pct / 100}`,
      role: "img", "aria-label": `Baumkronenanteil ${fmtInd("canopy_pct", a.v.canopy_pct)}, Marke bei ${fmt(mark)} Prozent`,
    },
    h("span", { class: "t-value-md", "aria-hidden": "true" }, fmtInd("canopy_pct", a.v.canopy_pct)),
    h("span", { class: "ss-meter-mark t-label-sm", style: `--at:${mark / 100}`, "aria-hidden": "true" },
      withUnit(fmt(mark), "%"))));
}

function flag(a) {
  return h("div", { class: "mon-flag" },
    a.hv
      ? h("p", { class: "ss-key t-label" }, h("span", { class: "ss-dot ss-dot--scarlet" }), "Hitzeviertel")
      : h("p", { class: "t-label" }, "Kein Hitzeviertel"),
    reconstructed() ? h("p", { class: "t-label-sm ss-muted" }, "rekonstruiert, nicht amtlich") : null);
}

function claimList(a) {
  return h("div", { class: "mon-claims" },
    a.claims.map((c) => [h("p", { class: "t-body" }, c.text_de), cite(c.sources)]));
}

function openSheet(id, from) {
  const a = BY_ID.get(id);
  if (!a) return;
  opener = from || document.activeElement;
  hideTip();
  const sheet = $("sheet");
  // Decoration only: the hotter the daytime rank, the larger the sun (1 to 1.9).
  const heat = 1 - (a.rank.pet14h - 1) / (AREAS.length - 1);
  sheet.replaceChildren(
    h("div", { class: "ss-sky ss-sky--short", style: `--sun:${(1 + 0.9 * heat).toFixed(3)}`, "aria-hidden": "true" }),
    h("div", { class: "mon-sheet-body" },
      h("header", { class: "mon-sheet-head" },
        h("div", {},
          h("p", { class: "t-label-sm ss-muted" }, `Planungsraum in ${a.bez}`),
          h("h2", { class: "t-title", id: "sheet-title" }, a.name),
          h("p", { class: "t-body-sm ss-muted" }, a.bzr)),
        h("button", { type: "button", class: "ss-btn ss-btn--secondary t-body-sm", onclick: () => sheet.close() },
          "Schließen")),
      flag(a),
      h("button", { type: "button", class: "ss-btn ss-btn--primary t-body-sm mon-brief-btn", onclick: openBrief },
        "Kurzbericht"),
      h("div", { class: "mon-sheet-stats" }, M.indicators.map((ind) => indicatorStat(a, ind))),
      canopyMeter(a),
      h("h3", { class: "t-label" }, "Befunde mit Quellen"),
      claimList(a)));
  state.sel = id;
  writeHash();
  if (!sheet.open) sheet.showModal();
  sheet.scrollTop = 0;
}

/* ---------- brief ---------- */

function briefText(a) {
  const hv = M.hitzeviertel;
  return [
    `Kurzbericht: ${a.name} (${a.bez})`,
    `Auswertung vom ${fmtDate(M.meta.generated)}`,
    "",
    ...a.claims.flatMap((c) => [c.text_de, citeText(c.sources), ""]),
    "Hitzeviertel",
    hv.definition_de,
    citeText(hv.sources),
    "",
    "Unabhängige Analyse, kein Angebot des Landes Berlin",
    `Lizenz: ${M.meta.license}`,
  ].join("\n");
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const area = h("textarea", { readonly: true, class: "mon-vh" }, text);
    $("brief").append(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  }
}

function openBrief() {
  const a = BY_ID.get(state.sel);
  const hv = M.hitzeviertel;
  const done = h("p", { class: "t-body-sm mon-copied", role: "status" });
  const brief = $("brief");
  brief.replaceChildren(h("article", {},
    h("div", { class: "mon-brief-actions" },
      h("button", {
        type: "button", class: "ss-btn ss-btn--primary t-body-sm",
        onclick: async () => {
          done.textContent = (await copy(briefText(a)))
            ? "Text kopiert." : "Kopieren nicht möglich. Bitte den Text markieren und kopieren.";
        },
      }, "Text kopieren"),
      h("button", { type: "button", class: "ss-btn ss-btn--secondary t-body-sm", onclick: () => window.print() }, "Drucken"),
      h("button", { type: "button", class: "ss-btn ss-btn--secondary t-body-sm", onclick: () => brief.close() }, "Schließen"),
      done),
    h("p", { class: "t-label-sm ss-muted" }, "Kurzbericht"),
    h("h2", { class: "t-title", id: "brief-title" }, a.name),
    h("p", { class: "t-body-sm ss-muted" }, `Planungsraum in ${a.bez}, Auswertung vom ${fmtDate(M.meta.generated)}`),
    flag(a),
    claimList(a),
    h("h3", { class: "t-label" }, "Hitzeviertel"),
    h("div", { class: "mon-claims" }, h("p", { class: "t-body" }, hv.definition_de), cite(hv.sources)),
    h("p", { class: "t-body-sm mon-brief-foot" }, "Unabhängige Analyse, kein Angebot des Landes Berlin"),
    h("p", { class: "t-label-sm ss-muted" }, `Lizenz: ${M.meta.license}`)));
  brief.showModal();
  brief.scrollTop = 0;
}

/* ---------- hash routing ---------- */

function readHash() {
  const parts = location.hash.slice(1).split("&");
  const view = parts.find((p) => VIEWS.includes(p));
  const sel = parts.find((p) => p.startsWith("plr="))?.slice(4);
  return { view: view || "tabelle", sel: BY_ID.has(sel) ? sel : null };
}

function writeHash() {
  const hash = "#" + state.view + (state.sel ? `&plr=${state.sel}` : "");
  if (location.hash !== hash) history.replaceState(null, "", hash);
}

function applyHash() {
  const { view, sel } = readHash();
  if (view !== state.view) setState({ view });
  if (sel && sel !== state.sel) openSheet(sel, null);
  if (!sel && $("sheet").open) $("sheet").close();
  writeHash();
}

/* ---------- start ---------- */

function initControls() {
  const bez = $("f-bez");
  for (const s of M.scopes.bezirke) bez.append(h("option", { value: s.name }, s.name));
  bez.addEventListener("change", () => {
    setState({ bez: bez.value });
    renderSummary();
  });
  $("f-q").addEventListener("input", (ev) => setState({ q: ev.target.value }));
  const labels = {
    low: "Sozialstatus niedrig oder sehr niedrig",
    below: `Baumkronen unter ${fmt(M.canopy_mark)} %`,
    hv: reconstructed() ? "Nur Hitzeviertel (rekonstruiert)" : "Nur Hitzeviertel",
  };
  $("chips").replaceChildren(...Object.keys(FILTERS).map((k) => h("button", {
    type: "button", class: "ss-chip t-label-sm", id: `f-${k}`, "aria-pressed": "false",
    onclick: () => setState({ [k]: !state[k] }),
  }, labels[k])));

  $("sheet").addEventListener("close", () => {
    state.sel = null;
    writeHash();
    const id = opener?.dataset?.id;
    const back = opener?.isConnected ? opener
      : id && document.querySelector(`.mon-open[data-id="${CSS.escape(id)}"]`);
    back?.focus();
    opener = null;
  });
  addEventListener("hashchange", applyHash);
}

async function start() {
  try {
    await load();
  } catch (err) {
    $("status").textContent = "Die Daten konnten nicht geladen werden. Bitte die Seite neu laden.";
    console.warn(err);
    return;
  }
  $("date").textContent = fmtDate(M.meta.generated);
  $("date").setAttribute("datetime", M.meta.generated);
  $("foot-data").textContent = `Auswertung vom ${fmtDate(M.meta.generated)}. Lizenz: ${M.meta.license}`;
  initControls();
  renderSummary();
  $("work").hidden = false;
  const { view, sel } = readHash();
  setState({ view });
  if (sel) openSheet(sel, null);
  writeHash();
}

start();
