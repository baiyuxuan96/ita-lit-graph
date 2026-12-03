/* Atlante della Letteratura Italiana — static front end.
 * All coordinates and neighbour lists are read from data/*.json, written by
 * `python -m atlante export` from the analysis outputs. Nothing is computed or
 * positioned here except the view (colours, filters, highlighting, chronology). */
"use strict";

const MODEL_ORDER = ["A", "A-verse", "A-prose", "B", "C"];
// Conventional genre labels from the catalogue folded into seven groups, for colour only.
const GENRE_GROUP = {
  "lyric verse": "Lyric & satire", "satirical verse": "Lyric & satire",
  "religious verse": "Religious & devotional", "didactic-religious verse": "Religious & devotional",
  "devotional prose": "Religious & devotional",
  "didactic-allegorical verse": "Didactic & treatises", "doctrinal prose": "Didactic & treatises",
  "didactic verse": "Didactic & treatises", "treatise / dialogue": "Didactic & treatises",
  "political prose": "Didactic & treatises", "philosophical prose": "Didactic & treatises",
  "literary criticism": "Didactic & treatises", "scientific prose": "Didactic & treatises",
  "narrative-allegorical verse": "Narrative", "narrative verse": "Narrative", "narrative prose": "Narrative",
  "historiography": "History & life-writing", "travel prose": "History & life-writing",
  "autobiography": "History & life-writing", "biography": "History & life-writing",
  "journalism": "History & life-writing",
  "theatre": "Theatre", "prosimetrum": "Prosimetrum",
};
const GROUP_ORDER = ["Lyric & satire", "Religious & devotional", "Didactic & treatises", "Narrative",
  "History & life-writing", "Theatre", "Prosimetrum"];
const FORM_ORDER = ["verse", "prose", "prosimetrum", "mixed"];
const SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]; // one-hue ramp

// The 3D map needs WebGL. Without it (switched off, blocked driver, some remote desktops) the
// same points are drawn as a 2D SVG chart on the x and y axes; `?2d` in the address forces this.
const HAS_WEBGL = (() => {
  try { const c = document.createElement("canvas"); return !!(window.WebGLRenderingContext && (c.getContext("webgl") || c.getContext("experimental-webgl"))); }
  catch (e) { return false; }
})();
const FLAT = !HAS_WEBGL || new URLSearchParams(location.search).has("2d");
const FLAT_LABELS = 60;

const S = {
  meta: null, sections: null, nb: {}, points: {}, detail: {}, // detail: work index -> Map(section id -> {excerpt, url, quality}) | 'loading' | 'error'
  set: null, model: "B", axes: [0, 1, 2], levels: { work: true, section: true, fine: false }, labels: true,
  showProj: true,
  colorBy: "genre", groupsOn: new Set(GROUP_ORDER), periodsOn: null, movement: "", author: "",
  dateFrom: null, dateTo: null,
  chrono: { on: false, pos: null, width: 50, cumulative: false, timer: null },
  sel: null, // {type:'work'|'section', i}
  nbOtherOnly: true,
};

const $ = (id) => document.getElementById(id);
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = (x, d = 2) => (x == null ? "—" : (+x).toFixed(d));
const pct = (x) => (x == null ? "" : (100 * x).toFixed(1) + "%");

async function getJSON(p) {
  const r = await fetch(p);
  if (!r.ok) throw new Error(`${p}: ${r.status}`);
  return r.json();
}

/* ---------- data access ---------- */
const setMeta = () => S.meta.sets[S.set];
const modelMeta = () => setMeta().models[S.model];
const isPCA = () => modelMeta().kind === "pca";
const work = (i) => S.meta.works[i];
const sec = (i) => S.sections[i];
// Excerpt, source link and quality of a section live in data/sections/<work id>.json, fetched
// the first time a section of that work is opened. Returns the detail, or null while loading.
function sectionDetail(si) {
  const s = sec(si), d = S.detail[s.w];
  if (d instanceof Map) return d.get(s.id) || {};
  if (d === "error") return { error: true };
  if (d !== "loading") {
    S.detail[s.w] = "loading";
    getJSON(`data/sections/${encodeURIComponent(work(s.w).id)}.json`)
      .then((L) => { S.detail[s.w] = new Map(L.map((x) => [x.id, x])); })
      .catch(() => { S.detail[s.w] = "error"; })
      .then(() => { if (S.sel && S.sel.type === "section" && sec(S.sel.i).w === s.w) renderInfo(); });
  }
  return null;
}
const groupOf = (w) => GENRE_GROUP[w.genre] || "Other";
const dateMid = (w) => (w.date.from + w.date.to) / 2;
const periodLabel = (p) => (S.meta.periods.find((x) => x.id === p) || { label: p }).label;
const modelsOfSet = () => MODEL_ORDER.filter((m) => setMeta().models[m]);

function projection() {
  const pr = (modelMeta().projections || [])[0];
  return S.showProj && pr ? pr : null;
}

async function loadPoints() {
  const key = `${S.set}/${S.model}`;
  if (!S.points[key]) S.points[key] = await getJSON(`data/sets/${S.set}/points_${S.model}.json`);
  const P = S.points[key];
  if (!P._secPos) {
    P._secPos = new Map(P.section.idx.map((si, k) => [si, k]));
    P._workPos = new Map(P.work.idx.map((wi, k) => [wi, k]));
  }
  const pr = projection();
  if (pr) {
    const pk = `${key}/${pr.id}`;
    if (!S.points[pk]) S.points[pk] = await getJSON(`data/sets/${S.set}/projected_${pr.id}_${S.model}.json`);
    const Q = S.points[pk];
    if (!Q._secPos) {
      Q._secPos = new Map(Q.section.idx.map((si, k) => [si, k]));
      Q._workPos = new Map(Q.work.idx.map((wi, k) => [wi, k]));
    }
    P._proj = Q;
  } else {
    P._proj = null;
  }
  return P;
}
const curPoints = () => S.points[`${S.set}/${S.model}`];

async function ensureNeighbours() {
  if (!S.nb[S.set]) S.nb[S.set] = await getJSON(`data/sets/${S.set}/neighbours_sections.json`);
}
function sectionNeighbours(i) {
  const all = S.nb[S.set];
  if (!all) return [];
  let d = all[S.model];
  if (typeof d === "string") d = all[d];
  const e = d && d[i];
  if (!e) return [];
  return S.nbOtherOnly ? e.other : e.all;
}

/* ---------- filters and chronology ---------- */
function workVisible(i) {
  const w = work(i);
  if (!S.groupsOn.has(groupOf(w))) return false;
  if (S.periodsOn && !S.periodsOn.has(w.period)) return false;
  if (S.movement && w.movement !== S.movement) return false;
  if (S.author && w.author !== S.author) return false;
  return w.date.to >= S.dateFrom && w.date.from <= S.dateTo;
}
// Chronology: works outside the current window stay on the map, greyed.
function inWindow(i) {
  if (!S.chrono.on) return true;
  const w = work(i), half = S.chrono.width / 2;
  const lo = S.chrono.cumulative ? -Infinity : S.chrono.pos - half;
  return w.date.to >= lo && w.date.from <= S.chrono.pos + half;
}

/* ---------- labels ---------- */
function workLabel(w) {
  const a = w.author.replace(/\s*\(.*$/, "");
  return `${/^Anonymous|^Various/.test(a) ? "" : a + ", "}${w.title}`;
}
const SHORT_TITLE = {
  "Libro della divina dottrina (Dialogo)": "Dialogo", "Elegia di Madonna Fiammetta": "Fiammetta",
  "Cronica delle cose occorrenti ne' tempi suoi": "Cronica", "Libro de' vizî e delle virtudi": "Vizî e virtudi",
  "De Jerusalem celesti; De Babilonia civitate infernali": "De Jerusalem / Babilonia",
  "Teseida delle nozze d'Emilia": "Teseida", "Rerum vulgarium fragmenta": "RVF", "Rime dei poeti siciliani": "Rime siciliane",
  "Il Milione (Tuscan version)": "Milione", "Fioretti di San Francesco": "Fioretti", "Specchio di vera penitenza": "Specchio",
  "Libro delle Tre Scritture": "Tre Scritture", "Discorsi sopra la prima Deca di Tito Livio": "Discorsi",
  "Opere (rime, selve, comento, canti)": "Opere", "Compendio de le istorie del Regno di Napoli": "Compendio",
  "Hypnerotomachia Poliphili": "Hypnerotomachia", "Il libro del Cortegiano": "Cortegiano",
  "Prose della volgar lingua": "Prose", "Spaccio de la bestia trionfante": "Spaccio",
  "La cena de le ceneri": "Cena de le ceneri", "Frammenti letterari e filosofici": "Frammenti",
  "Rime (Terze rime)": "Rime", "La Cortigiana (1525)": "Cortigiana",
};
function shortAuthor(a) {
  if (/^(Anonymous|Various)/.test(a)) return "";
  if (a === "Anonimo Romano") return "Anon. romano";
  if (a.startsWith("Dante")) return "Dante";
  if (a.startsWith("Marco Polo")) return "Polo";
  if (a.startsWith("Anton Francesco Grazzini")) return "Lasca";
  if (a.startsWith("Moderata Fonte")) return "Fonte";
  if (a.startsWith("Bernardo Dovizi")) return "Bibbiena";
  if (a === "Masuccio Salernitano") return "Masuccio";
  if (a.startsWith("Angelo Beolco")) return "Ruzante";
  if (a === "Isabella di Morra") return "Morra";
  const fixed = { "Faustina Maratti Zappi": "Maratti", "Petronilla Paolini Massimi": "Paolini Massimi",
    "Diodata Saluzzo Roero": "Saluzzo", "Isabella Teotochi Albrizzi": "Teotochi Albrizzi", "Massimo d'Azeglio": "d'Azeglio",
    "Vincenzo da Filicaja": "Filicaja", "Ciro di Pers": "Ciro di Pers", "Cristina Trivulzio di Belgioioso": "Belgioioso" };
  if (fixed[a]) return fixed[a];
  // several authors ("A, B and C"): first author's short name + "et al."
  if (/,| and /.test(a)) return `${shortAuthor(a.split(/,| and /)[0].trim())} et al.`;
  const s = a.replace(/\s*\(.*$/, "");
  // capitalised surname particles belong to the surname: De Sanctis, De Amicis, Da Ponte
  const part = s.match(/ ((?:De|Da|Di|Del|Della|Lo) \S+)$/);
  if (part) return part[1];
  return / (da|d'|di|de')\b/.test(s) && !/de' Medici/.test(s) ? s.split(" ")[0] : s.split(" ").slice(-1)[0];
}
function shortLabel(w) {
  const t = SHORT_TITLE[w.title] || w.title.replace(/^(Il|La|Le|I|Gli)\s+/, "");
  const a = shortAuthor(w.author);
  return a && a !== t ? `${a} · ${t}` : t;
}
const dateStr = (w) => (w.date.from === w.date.to ? `${w.date.from}` : `${w.date.from}–${w.date.to}`);

/* ---------- colour ---------- */
function colorOptions() {
  const opts = [["genre", "Genre (conventional, grouped)"], ["period", "Period (conventional)"], ["form", "Form"],
    ["date", "Date (conventional)"]];
  for (const k of S.meta.probe_keys) opts.push([`probe:${k}`, `Lexicon: ${S.meta.covariate_labels["probe_" + k] || k}`]);
  return opts;
}
const catPalette = () => [1, 2, 3, 4, 5, 6, 7, 8].map((i) => css(`--s${i}`));
function categoricalSpec() {
  const pal = catPalette();
  let cats = GROUP_ORDER;
  if (S.colorBy === "form") cats = FORM_ORDER;
  if (S.colorBy === "period") cats = S.meta.periods.map((p) => p.id);
  return { cats, color: (c) => pal[cats.indexOf(c)] || css("--ink-2"),
    label: (c) => (S.colorBy === "period" ? periodLabel(c) : c) };
}
function isDark() {
  const th = document.documentElement.dataset.theme;
  return th ? th === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
}
// Low values recede toward the surface: light-to-dark on a light page, dark-to-light on a dark one.
const ramp = () => (isDark() ? [...SEQ].reverse() : SEQ);
function seqColor(t) {
  const R = ramp();
  t = Math.max(0, Math.min(1, t));
  const x = t * (R.length - 1), i = Math.floor(x), f = x - i;
  if (i >= R.length - 1) return R[R.length - 1];
  const h = (s, k) => parseInt(s.slice(1 + 2 * k, 3 + 2 * k), 16);
  return "#" + [0, 1, 2].map((k) => Math.round(h(R[i], k) + f * (h(R[i + 1], k) - h(R[i], k))).toString(16).padStart(2, "0")).join("");
}
const isContinuous = () => S.colorBy === "date" || S.colorBy.startsWith("probe:");
function valueFor(kind, i) {
  const w = work(kind === "work" ? i : sec(i).w);
  if (S.colorBy === "date") return dateMid(w);
  if (S.colorBy.startsWith("probe:")) {
    const k = S.colorBy.slice(6), ki = S.meta.probe_keys.indexOf(k);
    return kind === "work" ? w.probes[k] : sec(i).probes[ki];
  }
  if (S.colorBy === "form") return kind === "work" ? w.form : sec(i).form;
  if (S.colorBy === "period") return w.period;
  return groupOf(w);
}
let _range = null;
function continuousRange() {
  if (_range && _range.key === S.colorBy) return _range.v;
  const vals = S.meta.works.map((_, i) => valueFor("work", i)).sort((a, b) => a - b);
  _range = { key: S.colorBy, v: [vals[0], vals[vals.length - 1]] }; // scale set by works; sections beyond are clipped
  return _range.v;
}
function colorFor(kind, i) {
  const v = valueFor(kind, i);
  if (isContinuous()) {
    const [lo, hi] = continuousRange();
    return seqColor((v - lo) / (hi - lo || 1));
  }
  return categoricalSpec().color(v);
}

/* ---------- plot ---------- */
function axisTitle(k) {
  const ax = modelMeta().axes[k];
  if (!isPCA()) return `UMAP ${k + 1}`;
  const lab = ax.interpretation && ax.interpretation.label ? ` · ${ax.interpretation.label}*` : "";
  return `${ax.name} (${pct(ax.explained_variance)})${lab}`;
}

function buildTraces(P) {
  const traces = [];
  const ax = S.axes;
  const pick = (xyz) => [xyz[ax[0]], xyz[ax[1]], xyz[ax[2]]];
  const selected = S.sel != null;
  const dimColor = css("--dim");
  const hl = highlightSet(P);
  const faded = (wi) => (selected ? !hl.works.has(wi) : !inWindow(wi));
  const add = (name, rows, opts) => {
    if (!rows.length) return;
    const t = {
      type: FLAT ? "scatter" : "scatter3d", mode: "markers", name, showlegend: false,
      x: rows.map((r) => r.p[0]), y: rows.map((r) => r.p[1]),
      customdata: rows.map((r) => r.cd), hovertext: rows.map((r) => r.h), hoverinfo: "text",
      marker: { size: opts.size, color: rows.map((r) => r.c), opacity: opts.opacity, line: opts.line || { width: 0 } },
    };
    if (opts.text) { t.mode = "markers+text"; t.text = rows.map((r) => r.t || ""); t.textposition = "top center";
      t.textfont = { size: 11, color: css("--ink") }; }
    if (opts.symbol) t.marker.symbol = opts.symbol;
    if (!FLAT) t.z = rows.map((r) => r.p[2]);
    else t.marker.size = opts.size * 1.4; // SVG markers draw smaller than 3D ones at the same size
    traces.push(t);
  };
  const layers = [[P, false]];
  if (P._proj) layers.push([P._proj, true]);
  for (const [Q, proj] of layers) {
    const tag = proj ? " (projected)" : "";
    if (S.levels.fine && Q.fine) {
      const live = [], dim = [];
      Q.fine.xyz.forEach((xyz, k) => {
        const wi = Q.fine.w[k];
        if (!workVisible(wi)) return;
        const s0 = Q.fine.sections[k][0];
        const f = faded(wi) && !(selected && hl.fine.has(`${proj}:${k}`));
        (f ? dim : live).push({ p: pick(xyz), cd: ["fine", k, proj], c: f ? dimColor : colorFor("section", s0 ?? 0),
          h: `${esc(shortLabel(work(wi)))}${tag}<br>${esc(s0 != null ? sec(s0).label : "")}<br>${Q.fine.level} · ${Q.fine.n_words[k]} words` });
      });
      add(Q.fine.level + "-dim" + tag, dim, { size: 2, opacity: 0.2, symbol: proj ? "diamond" : undefined });
      add(Q.fine.level + tag, live, { size: proj ? 2.4 : 2, opacity: 0.6, symbol: proj ? "diamond" : undefined });
    }
    if (S.levels.section) {
      const live = [], dim = [];
      Q.section.idx.forEach((si, k) => {
        const s = sec(si);
        if (!workVisible(s.w)) return;
        if (selected && hl.sections.has(si) && !proj) return; // drawn in the highlight layer
        const f = faded(s.w);
        (f ? dim : live).push({ p: pick(Q.section.xyz[k]), cd: ["section", si, proj], c: f ? dimColor : colorFor("section", si),
          h: `<b>${esc(shortLabel(work(s.w)))}</b>${tag}<br>${esc(s.label)}<br>${s.n_words} words` });
      });
      add("sections-dim" + tag, dim, { size: 3, opacity: 0.25, symbol: proj ? "diamond" : undefined });
      add("sections" + tag, live, { size: proj ? 3.4 : 3.2, opacity: 0.8, symbol: proj ? "diamond" : undefined });
    }
    if (S.levels.work) {
      const live = [], dim = [];
      Q.work.idx.forEach((wi, k) => {
        if (!workVisible(wi)) return;
        const w = work(wi), f = faded(wi);
        (f ? dim : live).push({ p: pick(Q.work.xyz[k]), cd: ["work", wi, proj], c: f ? dimColor : colorFor("work", wi),
          t: S.labels && !f ? shortLabel(w) : "",
          h: `<b>${esc(workLabel(w))}</b>${tag}<br>${dateStr(w)} · ${esc(w.genre)} · ${esc(periodLabel(w.period))}` });
      });
      add("works-dim" + tag, dim, { size: 7, opacity: 0.35, symbol: proj ? "diamond" : undefined });
      // in 2D, labels of more than FLAT_LABELS works overprint each other (no rotation to separate them)
      add("works" + tag, live, { size: proj ? 8 : 9, opacity: 1, text: S.labels && (!FLAT || live.length <= FLAT_LABELS), symbol: proj ? "diamond" : undefined,
        line: { width: 1, color: css("--surface") } });
    }
  }
  if (selected) {
    const rows = [];
    for (const [si, role] of hl.sections) {
      const Q = P._secPos.has(si) ? P : P._proj;
      const k = Q && Q._secPos.get(si);
      if (k == null) continue;
      rows.push({ p: pick(Q.section.xyz[k]), cd: ["section", si, Q !== P], c: role === "self" ? css("--ink") : colorFor("section", si),
        h: `<b>${esc(shortLabel(work(sec(si).w)))}</b><br>${esc(sec(si).label)}${role.startsWith("nb") ? "<br>neighbour " + role.slice(2) : ""}`,
        t: role.startsWith("nb") ? role.slice(2) : "" });
    }
    if (S.sel.type === "section") add("highlight", rows, { size: 6, opacity: 1, text: true, line: { width: 1, color: css("--surface") } });
    else add("highlight", rows, { size: 3.8, opacity: 0.95 });
    if (S.sel.type === "work") {
      for (const Q of [P, P._proj]) {
        const k = Q && Q._workPos.get(S.sel.i);
        if (k != null) add("selected", [{ p: pick(Q.work.xyz[k]), cd: ["work", S.sel.i, Q !== P], c: "rgba(0,0,0,0)",
          h: esc(workLabel(work(S.sel.i))) }], { size: 16, opacity: 1, line: { width: 3, color: css("--ink") } });
      }
    }
  }
  return traces;
}

function highlightSet(P) {
  const out = { works: new Set(), sections: new Map(), fine: new Set() };
  if (!S.sel) return out;
  if (S.sel.type === "work") {
    out.works.add(S.sel.i);
    (modelMeta().neighbours_work[work(S.sel.i).id] || []).slice(0, 5).forEach(([id]) => out.works.add(widx(id)));
    for (const Q of [P, P._proj]) {
      if (!Q) continue;
      if (S.levels.section) Q.section.idx.forEach((si) => { if (sec(si).w === S.sel.i) out.sections.set(si, "member"); });
      if (S.levels.fine) Q.fine.w.forEach((wi, k) => { if (wi === S.sel.i) out.fine.add(`${Q !== P}:${k}`); });
    }
  } else {
    out.works.add(sec(S.sel.i).w);
    out.sections.set(S.sel.i, "self");
    sectionNeighbours(S.sel.i).forEach(([j], r) => { if (!out.sections.has(j)) out.sections.set(j, "nb" + (r + 1)); });
    for (const Q of [P, P._proj]) {
      if (Q && S.levels.fine) Q.fine.sections.forEach((ss, k) => { if (ss.includes(S.sel.i)) out.fine.add(`${Q !== P}:${k}`); });
    }
  }
  return out;
}

let _widx = null;
const widx = (id) => (_widx ||= new Map(S.meta.works.map((w, i) => [w.id, i]))).get(id);

function layout() {
  const ink = css("--ink"), ink2 = css("--ink-2"), hair = css("--hair"), surf = css("--surface");
  const axis = (k) => ({
    title: { text: axisTitle(k), font: { size: 11, color: ink2 } }, showspikes: false,
    gridcolor: hair, zerolinecolor: css("--axis"), tickfont: { size: 10, color: ink2 },
    backgroundcolor: surf, showbackground: false, showticklabels: isPCA(),
  });
  const rev = `${S.set}/${S.model}`;
  if (FLAT) {
    const ax2 = (k) => ({ title: { text: axisTitle(k), font: { size: 11, color: ink2 }, standoff: 6 }, gridcolor: hair,
      zerolinecolor: css("--axis"), tickfont: { size: 10, color: ink2 }, showticklabels: isPCA(), automargin: true });
    return {
      paper_bgcolor: surf, plot_bgcolor: surf, margin: { l: 10, r: 10, t: 10, b: 10 }, uirevision: rev, dragmode: "pan",
      hovermode: "closest", hoverlabel: { bgcolor: surf, bordercolor: hair, font: { color: ink, size: 12 } },
      xaxis: ax2(0), yaxis: ax2(1),
      font: { family: 'system-ui, -apple-system, "Segoe UI", sans-serif', color: ink },
    };
  }
  return {
    paper_bgcolor: surf, plot_bgcolor: surf, margin: { l: 0, r: 0, t: 0, b: 0 },
    uirevision: rev, hoverlabel: { bgcolor: surf, bordercolor: hair, font: { color: ink, size: 12 } },
    scene: { xaxis: axis(0), yaxis: axis(1), zaxis: axis(2), aspectmode: "cube", uirevision: rev,
      camera: { eye: { x: 1.2, y: 1.2, z: 0.7 } } },
    font: { family: 'system-ui, -apple-system, "Segoe UI", sans-serif', color: ink },
  };
}

async function render() {
  const P = await loadPoints();
  await Plotly.react("plot", buildTraces(P), layout(), { displaylogo: false, responsive: true,
    scrollZoom: window.innerWidth > 1100 ? true : "cartesian", modeBarButtonsToRemove: ["resetCameraLastSave3d"] });
  renderFoot(P);
}

function renderFoot(P) {
  const m = modelMeta();
  const nVis = P.work.idx.filter(workVisible).length;
  const nProj = P._proj ? P._proj.work.idx.filter(workVisible).length : 0;
  const chrono = S.chrono.on
    ? `Chronology: ${S.chrono.cumulative ? "up to" : "window"} ${S.chrono.cumulative ? Math.round(S.chrono.pos + S.chrono.width / 2)
      : `${Math.round(S.chrono.pos - S.chrono.width / 2)}–${Math.round(S.chrono.pos + S.chrono.width / 2)}`}; works outside it are grey. ` : "";
  $("plotfoot").innerHTML =
    `${nVis} of ${P.work.idx.length} works${nProj ? ` + ${nProj} projected (◆)` : ""} · ${P.section.idx.length.toLocaleString()} sections · ` +
    `${P.fine.id.length.toLocaleString()} ${P.fine.level}s in this model. ${chrono}` +
    (isPCA() ? `Axis titles marked * carry a human interpretation (see the panel). ` : `UMAP axes have no meaning. `) +
    (FLAT && S.labels && nVis > FLAT_LABELS ? `Work labels appear when ${FLAT_LABELS} works or fewer are shown (narrow the years or filters); hover for names. ` : "") +
    `Neighbour lists are computed in the full space (${esc(m.neighbour_space)}), not from the ${FLAT ? "2D" : "3D"} view.`;
}

/* ---------- side panels ---------- */
function renderBanner() {
  const m = modelMeta(), st = setMeta();
  const pr = (m.projections || [])[0];
  $("banner").innerHTML = `<strong>${esc(st.label)} · ${esc(m.title)}.</strong> ${esc(m.short)}
    ${st.frozen ? `<span class="tag">frozen: archived results, never refitted</span>` : ""}
    <ul>${m.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}
    ${!st.frozen && st.periods === "all" ? `<li>The axes are fitted on every period at once, so they capture differences between periods as well as within them.${Object.keys(S.meta.sets).length > 1 ? " Period models (version menu) show each period's own structure." : " Use the year range to look at one span of time; positions do not change."}</li>` : ""}
    ${pr ? `<li>◆ Projected works (${esc(pr.periods.map(periodLabel).join(", "))}) are placed on these frozen axes with the frozen model's own transformations; they did not shape the axes.</li>` : ""}</ul>`;
}

function renderModels() {
  $("models").innerHTML = modelsOfSet().map((m) => {
    const mm = setMeta().models[m];
    return `<button type="button" data-m="${m}" aria-pressed="${m === S.model}" title="${esc(mm.short)}">${esc(mm.title)}</button>`;
  }).join("");
  $("models").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => setModel(b.dataset.m)));
  $("set").innerHTML = Object.values(S.meta.sets).map((s) =>
    `<option value="${esc(s.id)}">${esc(s.label)}</option>`).join("");
  $("set").value = S.set;
  // a site built with a single model set (python -m atlante.site) has no version menu
  $("set").closest(".setsel").style.display = Object.keys(S.meta.sets).length > 1 ? "" : "none";
  const hasProj = Object.values(setMeta().models).some((m) => (m.projections || []).length);
  $("proj-ctl").style.display = hasProj ? "" : "none";
}

function renderAxisControls() {
  const m = modelMeta();
  $("axes-ctl").style.display = isPCA() ? "" : "none";
  if (!isPCA()) return;
  const opts = m.axes.filter((a) => a.explained_variance != null)
    .map((a, k) => `<option value="${k}">${a.name} (${pct(a.explained_variance)})</option>`).join("");
  [0, 1, 2].forEach((j) => { const el = $("ax" + j); el.innerHTML = opts; el.value = S.axes[j]; });
}

function worksInView() {
  const P = curPoints();
  const ids = new Set(P ? P.work.idx : setMeta().works);
  if (P && P._proj) P._proj.work.idx.forEach((i) => ids.add(i));
  return [...ids];
}

function renderLegend() {
  const box = $("legend");
  if (isContinuous()) {
    const [lo, hi] = continuousRange();
    const unit = S.colorBy === "date" ? "" : " per 1,000 words";
    box.innerHTML = `<div class="gradient" style="background:linear-gradient(90deg,${ramp().join(",")})"></div>
      <div class="gradlabels"><span>${S.colorBy === "date" ? Math.round(lo) : fmt(lo, 1)}</span><span>${S.colorBy === "date" ? Math.round(hi) : fmt(hi, 1) + unit}</span></div>`;
    $("color-note").textContent = S.colorBy === "date"
      ? "Midpoint of the conventional date range in the catalogue. Not used for placement."
      : "Tier-I probe lexicon (hand-made, interpretive): hits per 1,000 words. Never used for placement. Segments and passages take their section's value.";
    return;
  }
  const spec = categoricalSpec();
  const counts = new Map();
  worksInView().forEach((wi) => { const v = valueFor("work", wi); counts.set(v, (counts.get(v) || 0) + 1); });
  box.innerHTML = spec.cats.filter((c) => counts.has(c)).map((c) => {
    const off = (S.colorBy === "genre" && !S.groupsOn.has(c)) || (S.colorBy === "period" && S.periodsOn && !S.periodsOn.has(c));
    return `<div class="item${off ? " off" : ""}" data-c="${esc(c)}"><span class="sw" style="background:${spec.color(c)}"></span>${esc(spec.label(c))}<span class="n">${counts.get(c)}</span></div>`;
  }).join("");
  box.querySelectorAll(".item").forEach((el) => el.addEventListener("click", () => {
    const c = el.dataset.c;
    // click isolates a class; clicking the only visible class restores all
    if (S.colorBy === "genre") {
      S.groupsOn = S.groupsOn.size === 1 && S.groupsOn.has(c) ? new Set(GROUP_ORDER) : new Set([c]);
    } else if (S.colorBy === "period") {
      S.periodsOn = S.periodsOn && S.periodsOn.size === 1 && S.periodsOn.has(c) ? null : new Set([c]);
    } else return;
    renderFilters(); renderLegend(); render();
  }));
  $("color-note").textContent = S.colorBy === "form" ? "Section form is the form of its text; work form is from the catalogue."
    : "Conventional catalogue labels; used only for colour. Click a class to isolate it.";
}

function renderFilters() {
  const present = new Set(worksInView().map((i) => work(i).period));
  $("filter-periods").innerHTML = S.meta.periods.filter((p) => present.has(p.id)).map((p) =>
    `<button type="button" class="chip" aria-pressed="${!S.periodsOn || S.periodsOn.has(p.id)}" data-p="${esc(p.id)}">${esc(p.label)}</button>`).join("");
  $("filter-periods").querySelectorAll(".chip").forEach((b) => b.addEventListener("click", () => {
    const p = b.dataset.p;
    const on = S.periodsOn || new Set(present);
    on.has(p) ? on.delete(p) : on.add(p);
    S.periodsOn = on.size === present.size ? null : on;
    renderFilters(); renderLegend(); render();
  }));
  $("filter-groups").innerHTML = GROUP_ORDER.map((g) =>
    `<button type="button" class="chip" aria-pressed="${S.groupsOn.has(g)}" data-g="${esc(g)}">${esc(g)}</button>`).join("");
  $("filter-groups").querySelectorAll(".chip").forEach((b) => b.addEventListener("click", () => {
    const g = b.dataset.g;
    S.groupsOn.has(g) ? S.groupsOn.delete(g) : S.groupsOn.add(g);
    renderFilters(); renderLegend(); render();
  }));
  const ws = worksInView().map(work);
  const opt = (vals, cur, all) => `<option value="">${all}</option>` +
    [...new Set(vals)].filter(Boolean).sort((a, b) => a.localeCompare(b)).map((v) =>
      `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(v)}</option>`).join("");
  $("filter-movement").innerHTML = opt(ws.map((w) => w.movement), S.movement, "All movements and traditions");
  $("filter-author").innerHTML = opt(ws.map((w) => w.author), S.author, "All authors");
  renderYears();
}

// Year range: number boxes, two-handle slider, count and link all follow S.dateFrom / S.dateTo.
function renderYears() {
  const [lo, hi] = dateBounds();
  $("date-from").value = S.dateFrom; $("date-to").value = S.dateTo;
  $("year-lo").value = S.dateFrom; $("year-hi").value = S.dateTo;
  const f = $("yrange-fill"), span = hi - lo || 1;
  f.style.left = `${(100 * (Math.max(S.dateFrom, lo) - lo)) / span}%`;
  f.style.right = `${(100 * (hi - Math.min(S.dateTo, hi))) / span}%`;
  const ws = setMeta().works, n = ws.filter((i) => work(i).date.to >= S.dateFrom && work(i).date.from <= S.dateTo).length;
  $("years-count").textContent = S.dateFrom <= lo && S.dateTo >= hi ? `all ${ws.length} works` : `${S.dateFrom}–${S.dateTo}: ${n} of ${ws.length} works`;
}
function setYears(a, b, link = true) {
  const [lo, hi] = dateBounds();
  a = Number.isFinite(a) ? Math.round(a) : lo; b = Number.isFinite(b) ? Math.round(b) : hi;
  if (a > b) [a, b] = [b, a];
  S.dateFrom = Math.max(lo, a); S.dateTo = Math.min(hi, b);
  renderYears(); render();
  if (link) writeHash(); // not on every slider step: Safari limits URL updates
}

function renderChrono() {
  const [lo, hi] = dateBounds();
  const sl = $("chrono-pos");
  sl.min = lo; sl.max = hi; sl.step = 5;
  if (S.chrono.pos == null) S.chrono.pos = lo;
  sl.value = S.chrono.pos;
  $("chrono-on").checked = S.chrono.on;
  $("chrono-width").value = S.chrono.width;
  $("chrono-cum").checked = S.chrono.cumulative;
  $("chrono-play").textContent = S.chrono.timer ? "❚❚ Pause" : "▶ Play";
  const half = S.chrono.width / 2;
  $("chrono-label").textContent = S.chrono.on
    ? (S.chrono.cumulative ? `up to ${Math.round(S.chrono.pos + half)}` : `${Math.round(S.chrono.pos - half)}–${Math.round(S.chrono.pos + half)}`)
    : "off";
}
function dateBounds() {
  const ws = S.meta.works;
  return [Math.floor(Math.min(...ws.map((w) => w.date.from)) / 10) * 10, Math.ceil(Math.max(...ws.map((w) => w.date.to)) / 10) * 10];
}
function chronoPlay() {
  if (S.chrono.timer) { clearInterval(S.chrono.timer); S.chrono.timer = null; renderChrono(); return; }
  const [lo, hi] = dateBounds();
  S.chrono.on = true;
  if (S.chrono.pos >= hi) S.chrono.pos = lo;
  S.chrono.timer = setInterval(() => {
    S.chrono.pos = Math.min(hi, S.chrono.pos + 10);
    if (S.chrono.pos >= hi) { clearInterval(S.chrono.timer); S.chrono.timer = null; }
    renderChrono(); render();
  }, 700);
  renderChrono(); render();
}

function nbList(pairs, n = 6) {
  return `<ol class="nblist">${pairs.slice(0, n).map(([id, d]) => {
    const j = widx(id);
    return j == null ? "" : `<li data-w="${j}"><span>${esc(shortLabel(work(j)))}</span><span class="d">${fmt(d, 3)}</span></li>`;
  }).join("")}</ol>`;
}

function probeBars(vals) {
  const keys = S.meta.probe_keys;
  const max = {};
  keys.forEach((k) => { max[k] = Math.max(...S.meta.works.map((w) => w.probes[k])); });
  return `<div class="bars">${keys.map((k, i) => {
    const v = vals[i];
    return `<span>${esc((S.meta.covariate_labels["probe_" + k] || k).replace(" lexicon", ""))}</span>
      <span class="bar"><span style="width:${Math.min(100, (100 * v) / (max[k] || 1)).toFixed(0)}%"></span></span><span class="v">${fmt(v, 1)}</span>`;
  }).join("")}</div>`;
}

function coordsLine(kind, i) {
  const P = curPoints();
  for (const [Q, proj] of [[P, false], [P._proj, true]]) {
    if (!Q) continue;
    const pos = kind === "work" ? Q._workPos.get(i) : Q._secPos.get(i);
    if (pos == null) continue;
    const xyz = (kind === "work" ? Q.work : Q.section).xyz[pos];
    const names = modelMeta().axes.map((a) => a.name);
    return (proj ? "◆ projected · " : "") + S.axes.map((a) => `${names[a]} ${fmt(xyz[a], 3)}`).join(" · ");
  }
  return null;
}

function renderInfo() {
  const box = $("info");
  if (!S.sel) {
    box.innerHTML = `<p class="empty">Click a point, or search, to see a work or section: its catalogue data, computed position, nearest neighbours and a short excerpt.</p>
      <p class="note">Large points are works, small points sections${S.model.startsWith("A") ? " of at least 300 words" : ""}. Positions come only from the texts; the colours come from catalogue labels.</p>`;
    return;
  }
  if (S.sel.type === "work") renderWorkInfo(S.sel.i); else renderSectionInfo(S.sel.i);
  box.insertAdjacentHTML("afterbegin", `<button type="button" class="linkbtn clear" id="clear-sel">Clear selection ✕</button>` +
    `<button type="button" class="linkbtn mapback" id="map-back">↑ Back to map</button>`);
  $("clear-sel").addEventListener("click", () => select(null));
  $("map-back").addEventListener("click", () => $("plot").scrollIntoView({ behavior: "smooth", block: "center" }));
}

function workNeighbourBlocks(wi) {
  const st = setMeta(), id = work(wi).id;
  const listFor = (m) => (st.models[m] && st.models[m].neighbours_work[id]) || null;
  let html = "";
  const a = listFor("A"), b = listFor("B");
  if (a || b) {
    html += `<h3>Nearest works · ${esc(st.label)} (full space)</h3><div class="nbcols">
      <div><h4>Style (A)</h4>${a ? nbList(a) : `<p class="note">Not in this model.</p>`}</div>
      <div><h4>Meaning (B/C)</h4>${b ? nbList(b) : `<p class="note">Not in this model.</p>`}</div></div>
      <p class="note">Distances: A Euclidean on standardised features; B cosine on mean embeddings. The two lists differ by design (style vs content).</p>`;
  }
  // projected work in a frozen set: nearest works of the frozen set
  for (const m of ["A", "B"]) {
    const pr = st.models[m] && (st.models[m].projections || []).find((p) => p.neighbours_work[id]);
    if (pr) {
      html += `<h3>Nearest ${esc(st.label)} works on its own axes · ${m === "A" ? "style" : "meaning"}</h3>
        ${nbList(pr.neighbours_work[id], 5)}<p class="note">◆ This work is projected: ${esc(pr.neighbours_space)}.</p>`;
    }
  }
  // nearest works in other periods (global set)
  const gm = st.models[S.model.startsWith("A") ? S.model : "B"];
  const byp = gm && gm.neighbours_work_by_period && gm.neighbours_work_by_period[id];
  if (byp && Object.keys(byp).length) {
    html += `<h3>Nearest works in other periods · ${S.model.startsWith("A") ? "style" : "meaning"}</h3>` +
      Object.entries(byp).map(([p, l]) => `<h4>${esc(periodLabel(p))}</h4>${nbList(l, 3)}`).join("") +
      `<p class="note">Computed in the full space of ${esc(st.label)}. Cross-period distances also reflect language change and editorial spelling.</p>`;
  }
  return html;
}

function renderWorkInfo(wi) {
  const w = work(wi);
  const c = coordsLine("work", wi);
  const flags = w.flags.length ? w.flags.map((f) => `<span class="tag">${esc(f.replace(/_/g, " "))}</span>`).join("") : "—";
  $("info").innerHTML = `
    <div class="kicker">Work · ${esc(periodLabel(w.period))}</div>
    <div class="title"><i>${esc(w.title)}</i></div>
    <div class="byline">${esc(w.author)} · ${dateStr(w)}${w.partial ? ` <span class="tag warn">partial text</span>` : ""}</div>
    <h3>Computed position · ${esc(setMeta().label)} · ${esc(modelMeta().title)}</h3>
    ${c ? `<div class="note">${c}</div>` : `<div class="note">This work has no point in this model.</div>`}
    ${workNeighbourBlocks(wi)}
    <h3>Lexicon indicators <span class="tag">interpretive · tier I</span></h3>
    ${probeBars(S.meta.probe_keys.map((k) => w.probes[k]))}
    <p class="note">Hits per 1,000 words of hand-made word lists. Bars are scaled to the corpus maximum.</p>
    <h3>Catalogue <span class="tag">not used for placement</span></h3>
    <dl class="kv">
      <dt>Period</dt><dd>${esc(periodLabel(w.period))}</dd>
      <dt>Movement</dt><dd>${esc(w.movement || "—")}</dd>
      <dt>Genre</dt><dd>${esc(w.genre)} <span class="muted">(${esc(groupOf(w))})</span></dd>
      <dt>Tradition</dt><dd>${esc(w.tradition)}</dd>
      <dt>Form</dt><dd>${esc(w.form)} · verse share ${(100 * w.verse_share).toFixed(0)}%</dd>
      <dt>Variety</dt><dd>${esc(w.variety)}${w.region ? ` · ${esc(w.region)}` : ""}</dd>
      <dt>Date</dt><dd>${dateStr(w)} <span class="muted">(${esc(w.date.note || "")}, conventional)</span></dd>
      <dt>Size</dt><dd>${w.n_words.toLocaleString()} words · ${w.n_sections} sections</dd>
      <dt>Flags</dt><dd>${flags}</dd>
    </dl>
    <h3>Source</h3>
    <dl class="kv">
      <dt>Edition</dt><dd>${esc(w.edition || "(none declared on Wikisource)")}</dd>
      <dt>Text</dt><dd>${w.source_url ? `<a href="${esc(w.source_url)}" target="_blank" rel="noopener">${esc(w.source_title)}</a>` : "it.wikisource (assembled from author pages)"}</dd>
      <dt>Licence</dt><dd>Transcription ${esc(w.rights.join(" / "))}</dd>
      ${w.notes ? `<dt>Notes</dt><dd>${esc(w.notes.replace(/^.*?GFDL\.\s*/, "")) || "—"}</dd>` : ""}
    </dl>`;
  bindNbClicks();
}

function renderSectionInfo(si) {
  const s = sec(si), w = work(s.w), d = sectionDetail(si);
  const c = coordsLine("section", si);
  const nbs = sectionNeighbours(si);
  const nbSpace = S.model.startsWith("A") ? "standardised style features (Euclidean)" : "length-adjusted e5 embedding (cosine)";
  $("info").innerHTML = `
    <div class="kicker">Section of <a href="#" data-w="${s.w}" class="wlink"><i>${esc(w.title)}</i></a> · ${esc(periodLabel(w.period))}</div>
    <div class="title">${esc(s.label)}</div>
    <div class="byline">${esc(w.author)} · ${s.n_words.toLocaleString()} words · ${esc(s.form)}</div>
    ${!d ? `<div class="note">Loading the excerpt…</div>`
      : d.error ? `<div class="note">The excerpt could not be loaded.</div>`
      : `<div class="excerpt">${esc(d.excerpt)}</div>
    <div class="note">Opening words of the original text (edition's spelling). ${d.url ? `<a href="${esc(d.url)}" target="_blank" rel="noopener">Full text on Wikisource</a>` : ""}${d.quality ? ` · transcription quality ${esc(d.quality)}` : ""}</div>`}
    <h3>Computed position · ${esc(setMeta().label)} · ${esc(modelMeta().title)}</h3>
    ${c ? `<div class="note">${c}</div>` : `<div class="note">No point in this model${S.model.startsWith("A") ? ": stylistic points need sections of at least 300 words. The section is still represented inside its pooled passage (turn on Passages)." : "."}</div>`}
    <h3>Nearest sections (full space)</h3>
    <label class="toggle"><input type="checkbox" id="nb-other" ${S.nbOtherOnly ? "checked" : ""}> other works only</label>
    ${nbs.length ? `<ol class="nblist">${nbs.map(([j, d]) => `<li data-s="${j}"><span>${esc(shortLabel(work(sec(j).w)))} › ${esc(sec(j).label)}</span><span class="d">${fmt(d, 3)}</span></li>`).join("")}</ol>`
      : `<p class="note">No neighbours for this section in ${esc(setMeta().label)}${setMeta().frozen ? " (projected sections have no neighbour lists in a frozen set)" : ""}.</p>`}
    <p class="note">Computed in ${nbSpace} within ${esc(setMeta().label)}. Numbers on the map mark these neighbours.</p>
    <h3>Lexicon indicators <span class="tag">interpretive · tier I</span></h3>
    ${probeBars(s.probes)}`;
  const t = $("nb-other");
  if (t) t.addEventListener("change", () => { S.nbOtherOnly = t.checked; renderInfo(); render(); });
  document.querySelectorAll(".wlink").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); select({ type: "work", i: +a.dataset.w }); }));
  bindNbClicks();
}

function bindNbClicks() {
  $("info").querySelectorAll("li[data-w]").forEach((li) => li.addEventListener("click", () => select({ type: "work", i: +li.dataset.w })));
  $("info").querySelectorAll("li[data-s]").forEach((li) => li.addEventListener("click", () => select({ type: "section", i: +li.dataset.s })));
}

function renderAxisInfo() {
  const m = modelMeta();
  const covLabel = (c) => S.meta.covariate_labels[c] || c;
  let html = `<h3>Axes of this view · ${esc(setMeta().label)}</h3>`;
  if (!isPCA()) {
    const v = (S.meta.validation_sets || {})[S.set] || null;
    html += `<p class="note">UMAP has no interpretable axes. ${esc(m.centroid_note || "")}</p>
      <p class="note">Parameters: ${m.params.n_neighbors} neighbours, min_dist ${m.params.min_dist}, ${esc(m.params.metric)} metric, seed ${m.seed}.
      ${v && v.C ? `Validation: work-level neighbourhoods across seeds overlap ${v.C.seed_stability_work_centroid_knn5_jaccard}; trustworthiness ${v.C.trustworthiness_umap3d_k10} (PCA 3D: ${v.C.trustworthiness_pca3d_k10}).` : "No seed-stability check was run for this set."}</p>`;
    $("axisinfo").innerHTML = html; return;
  }
  for (const k of S.axes) {
    const a = m.axes[k];
    if (!a) continue;
    const it = a.interpretation;
    html += `<div class="axis"><div class="axname">${a.name} <span class="muted">· ${pct(a.explained_variance)} of variance</span></div>`;
    html += `<div><span class="tag computed">computed</span></div>`;
    if (a.correlates) {
      html += a.correlates.length
        ? `<ul>${a.correlates.map((c) => `<li>${esc(covLabel(c.covariate))}: ρ = ${c.rho > 0 ? "+" : ""}${c.rho.toFixed(2)} <span class="muted">[${c.ci95[0].toFixed(2)}, ${c.ci95[1].toFixed(2)}]</span></li>`).join("")}</ul>`
        : `<ul><li class="muted">No work-level covariate with |ρ| ≥ 0.35 and a CI excluding 0.</li></ul>`;
    } else {
      html += `<ul><li class="muted">Correlations with covariates computed for the first three axes only.</li></ul>`;
    }
    if (a.loading_stability) html += `<div class="note">Loading stability (bootstrap over works, Tucker congruence): mean ${a.loading_stability.mean}, 5th pct ${a.loading_stability.p05}</div>`;
    if (a.loadings) {
      const f = (arr) => arr.slice(0, 5).map((x) => `${esc(x.feature)} ${x.loading > 0 ? "+" : ""}${x.loading.toFixed(2)}`).join(", ");
      html += `<div class="loadings">+ ${f(a.loadings.positive)}<br>− ${f(a.loadings.negative)}</div>`;
    }
    if (it) {
      html += `<div class="interp ${it.status === "none" ? "none" : ""}"><span class="tag ${it.status === "tentative" ? "tentative" : ""}">interpretation · ${esc(it.status)}</span>
        ${it.label ? `<strong>${esc(it.label)}.</strong> ` : ""}${esc(it.text)}</div>`;
    }
    html += `</div>`;
  }
  html += `<p class="note">${esc(S.meta.interpretation_note)} Axes of different model versions are separate fits: do not compare coordinates across versions.</p>`;
  $("axisinfo").innerHTML = html;
}

/* ---------- actions ---------- */
async function setSet(s) {
  S.set = s;
  if (!setMeta().models[S.model]) S.model = modelsOfSet().includes("B") ? "B" : modelsOfSet()[0];
  if (S.sel && S.sel.type === "section") await ensureNeighbours();
  await setModel(S.model);
  renderFilters();
}

async function setModel(m) {
  S.model = m;
  S.axes = [0, 1, 2];
  if (S.sel && S.sel.type === "section") await ensureNeighbours();
  renderModels(); renderAxisControls(); renderBanner(); renderAxisInfo();
  const P = await loadPoints();
  $("lv-fine-name").textContent = P.fine.level === "passage" ? "Passages" : "Segments";
  $("lv-fine-n").textContent = `(${P.fine.id.length.toLocaleString()})`;
  $("lv-section-n").textContent = `(${P.section.idx.length.toLocaleString()})`;
  await render();
  renderLegend(); renderInfo(); renderSelChip(); writeHash();
}

async function select(sel) {
  S.sel = sel;
  if (sel && sel.type === "section") await ensureNeighbours();
  renderInfo(); renderSelChip(); await render(); writeHash();
}

// On medium and narrow windows the details panel is below the map; the chip names the
// selection and jumps to the details, instead of scrolling the page away from the map.
function renderSelChip() {
  const chip = $("selchip");
  if (!S.sel) { chip.classList.remove("on"); return; }
  $("selchip-t").textContent = S.sel.type === "work" ? workLabel(work(S.sel.i)) : `${shortLabel(work(sec(S.sel.i).w))} › ${sec(S.sel.i).label}`;
  chip.classList.add("on");
}

function writeHash() {
  const p = new URLSearchParams({ v: S.set, m: S.model });
  if (S.sel) p.set("sel", S.sel.type === "work" ? "w:" + work(S.sel.i).id : "s:" + sec(S.sel.i).id);
  const [lo, hi] = dateBounds();
  if (S.dateFrom > lo || S.dateTo < hi) p.set("y", `${S.dateFrom}-${S.dateTo}`);
  history.replaceState(null, "", "#" + p.toString());
}
function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  if (p.get("v") && S.meta.sets[p.get("v")]) S.set = p.get("v");
  if (p.get("m") && setMeta().models[p.get("m")]) S.model = p.get("m");
  const y = /^(-?\d+)-(-?\d+)$/.exec(p.get("y") || "");
  if (y) {
    const [lo, hi] = dateBounds();
    S.dateFrom = Math.max(lo, Math.min(+y[1], +y[2])); S.dateTo = Math.min(hi, Math.max(+y[1], +y[2]));
  }
  const sel = p.get("sel");
  if (sel && sel.startsWith("w:")) { const i = widx(sel.slice(2)); if (i != null) S.sel = { type: "work", i }; }
  if (sel && sel.startsWith("s:")) { const i = S.sections.findIndex((s) => s.id === sel.slice(2)); if (i >= 0) S.sel = { type: "section", i }; }
}

/* ---------- search ---------- */
function norm(s) { return s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
let searchIndex = null;
function search(q) {
  q = norm(q.trim());
  if (q.length < 2) return [];
  searchIndex ||= [
    ...S.meta.works.map((w, i) => ({ type: "work", i, text: norm(`${w.author} ${w.title}`) })),
    ...S.sections.map((s, i) => ({ type: "section", i, text: norm(`${work(s.w).title} ${work(s.w).author} ${s.label}`) })),
  ];
  const terms = q.split(/\s+/);
  const hits = [];
  for (const e of searchIndex) {
    e.tokens ||= e.text.split(/[^a-z0-9]+/).filter(Boolean);
    let score = 0;
    for (const t of terms) {
      if (e.tokens.includes(t)) score += 3;
      else if (e.tokens.some((x) => x.startsWith(t))) score += 1;
      else { score = -1; break; }
    }
    if (score >= 0) hits.push([score + (e.type === "work" ? 0.5 : 0), e]);
  }
  hits.sort((a, b) => b[0] - a[0] || (a[1].type === "work" ? -1 : 0) - (b[1].type === "work" ? -1 : 0) || a[1].i - b[1].i);
  return hits.slice(0, 30).map((h) => h[1]);
}
function bindSearch() {
  const inp = $("search"), ul = $("results");
  let cur = [], active = -1;
  const show = () => {
    ul.innerHTML = cur.map((h, k) => h.type === "work"
      ? `<li data-k="${k}" aria-selected="${k === active}"><i>${esc(work(h.i).title)}</i> <span class="kind">· ${esc(work(h.i).author)}</span></li>`
      : `<li data-k="${k}" aria-selected="${k === active}">${esc(sec(h.i).label)} <span class="kind">· ${esc(shortLabel(work(sec(h.i).w)))}</span></li>`).join("");
    ul.style.display = cur.length ? "block" : "none";
    ul.querySelectorAll("li").forEach((li) => li.addEventListener("mousedown", (e) => { e.preventDefault(); pick(cur[+li.dataset.k]); }));
  };
  const pick = (h) => { if (!h) return; ul.style.display = "none"; inp.blur(); select({ type: h.type, i: h.i }); };
  inp.addEventListener("input", () => { cur = search(inp.value); active = -1; show(); });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { active = Math.min(cur.length - 1, active + 1); show(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { active = Math.max(0, active - 1); show(); e.preventDefault(); }
    else if (e.key === "Enter") pick(cur[Math.max(0, active)]);
    else if (e.key === "Escape") { ul.style.display = "none"; }
  });
  inp.addEventListener("blur", () => setTimeout(() => { ul.style.display = "none"; }, 100));
}

/* ---------- init ---------- */
async function init() {
  if (FLAT) {
    $("ax2").closest("label").style.display = "none";
    const n = $("flatnote");
    n.innerHTML = HAS_WEBGL
      ? `2D view (opened with <code>?2d</code>). <a href="${location.pathname}${location.hash}">Switch to the 3D map</a>.`
      : `This browser has 3D graphics (WebGL) switched off, so the map is shown in 2D: choose the two axes under Axes. ` +
        `To see it in 3D, turn on hardware acceleration in the browser settings (Chrome and Edge: Settings → System → ` +
        `"Use graphics acceleration when available") and reload.`;
    n.hidden = false;
  }
  [S.meta, S.sections] = await Promise.all([getJSON("data/meta.json"), getJSON("data/sections.json")]);
  S.set = S.meta.default_set;
  [S.dateFrom, S.dateTo] = dateBounds();
  readHash();
  if (!setMeta().models[S.model]) S.model = modelsOfSet()[0];
  if (S.sel && S.sel.type === "section") await ensureNeighbours();
  $("colorby").innerHTML = colorOptions().map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join("");
  $("colorby").value = S.colorBy;
  $("colorby").addEventListener("change", (e) => { S.colorBy = e.target.value; renderLegend(); render(); });
  $("set").addEventListener("change", (e) => setSet(e.target.value));
  $("proj").addEventListener("change", (e) => { S.showProj = e.target.checked; renderBanner(); render().then(renderLegend); });
  ["work", "section", "fine"].forEach((lv) => $("lv-" + lv).addEventListener("change", (e) => { S.levels[lv] = e.target.checked; render(); }));
  $("labels").addEventListener("change", (e) => { S.labels = e.target.checked; render(); });
  [0, 1, 2].forEach((j) => $("ax" + j).addEventListener("change", (e) => { S.axes[j] = +e.target.value; render(); renderAxisInfo(); renderInfo(); }));
  const [lo, hi] = dateBounds();
  const num = (id) => ($(id).value === "" ? NaN : +$(id).value);
  const boxChange = () => setYears(num("date-from"), num("date-to"));
  $("date-from").addEventListener("change", boxChange); $("date-to").addEventListener("change", boxChange);
  ["date-from", "date-to", "year-lo", "year-hi"].forEach((id) => { $(id).min = lo; $(id).max = hi; });
  // the handles cannot cross: each stops at the other
  $("year-lo").addEventListener("input", (e) => setYears(Math.min(+e.target.value, S.dateTo), S.dateTo, false));
  $("year-hi").addEventListener("input", (e) => setYears(S.dateFrom, Math.max(+e.target.value, S.dateFrom), false));
  ["year-lo", "year-hi"].forEach((id) => $(id).addEventListener("change", writeHash));
  $("filter-movement").addEventListener("change", (e) => { S.movement = e.target.value; render(); });
  $("filter-author").addEventListener("change", (e) => { S.author = e.target.value; render(); });
  $("reset-filters").addEventListener("click", () => {
    S.groupsOn = new Set(GROUP_ORDER); S.periodsOn = null; S.movement = ""; S.author = ""; [S.dateFrom, S.dateTo] = dateBounds();
    renderFilters(); renderLegend(); render(); writeHash();
  });
  // chronology
  $("chrono-on").addEventListener("change", (e) => { S.chrono.on = e.target.checked; renderChrono(); render(); });
  $("chrono-pos").addEventListener("input", (e) => { S.chrono.pos = +e.target.value; S.chrono.on = true; renderChrono(); render(); });
  $("chrono-width").addEventListener("change", (e) => { S.chrono.width = +e.target.value; renderChrono(); render(); });
  $("chrono-cum").addEventListener("change", (e) => { S.chrono.cumulative = e.target.checked; renderChrono(); render(); });
  $("chrono-play").addEventListener("click", chronoPlay);
  renderChrono();
  bindSearch();
  $("selchip-go").addEventListener("click", () => $("panel").scrollIntoView({ behavior: "smooth", block: "start" }));
  $("selchip-x").addEventListener("click", () => select(null));
  await setModel(S.model);
  renderFilters();
  const plot = $("plot");
  const pickPoint = (cd) => {
    if (!cd) return;
    if (cd[0] === "work") select({ type: "work", i: cd[1] });
    else if (cd[0] === "section") select({ type: "section", i: cd[1] });
    else if (cd[0] === "fine") {
      const P = curPoints(), Q = cd[2] ? P._proj : P;
      const ss = Q && Q.fine.sections[cd[1]];
      if (ss && ss.length) select({ type: "section", i: ss[0] });
    }
  };
  // Plotly's 3D click event is unreliable in some browsers; also select the hovered
  // point on a press-and-release without drag (a drag rotates the scene).
  let hovered = null, down = null, clicked = false;
  plot.on("plotly_hover", (ev) => { hovered = ev.points && ev.points[0] ? ev.points[0].customdata : null; });
  plot.on("plotly_unhover", () => { hovered = null; });
  plot.on("plotly_click", (ev) => { clicked = true; pickPoint(ev.points && ev.points[0] && ev.points[0].customdata); });
  plot.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; clicked = false; }, true);
  plot.addEventListener("pointerup", (e) => {
    if (!down) return;
    const moved = Math.hypot(e.clientX - down[0], e.clientY - down[1]);
    down = null;
    const cd = hovered;
    setTimeout(() => { if (!clicked && moved < 5 && cd) pickPoint(cd); }, 30);
  }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && document.activeElement === document.body) select(null); });
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { renderLegend(); render(); });
}

init().catch((err) => {
  document.getElementById("plot").innerHTML = `<p style="padding:20px">Could not load the atlas data: ${esc(err.message)}.<br>
    Run <code>python -m atlante export</code> and serve the <code>web/</code> folder over HTTP (e.g. <code>python -m http.server -d web</code>).</p>`;
  console.error(err);
});
