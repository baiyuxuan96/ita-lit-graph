/* Coverage page: reads data/catalogue.json (reports/coverage.json, written by
 * `python -m atlante coverage`) and data/meta.json. It states no numbers of its own. */
"use strict";
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const STATUS = [
  ["acquired", "complete text", "--s1"], ["partial", "partial text", "--s3"], ["metadata_only", "metadata only", "--s4"],
  ["excluded_copyright", "excluded: copyright", "--s8"], ["excluded_source", "excluded: no reliable source", "--s2"],
  ["excluded_quality", "excluded: unusable text", "--s5"], ["pending", "pending acquisition", "--s7"],
  ["not_attempted", "not yet researched", "--axis"],
];
const SLABEL = Object.fromEntries(STATUS.map(([k, l]) => [k, l]));
const SCOLOR = Object.fromEntries(STATUS.map(([k, , c]) => [k, css(c)]));

function stack(by) {
  const n = Object.values(by).reduce((a, b) => a + b, 0) || 1;
  return `<div class="stack" role="img" aria-label="${esc(STATUS.filter(([k]) => by[k]).map(([k, l]) => `${by[k]} ${l}`).join(", "))}">${
    STATUS.filter(([k]) => by[k]).map(([k, l]) => `<span title="${by[k]} ${esc(l)}" style="width:${(100 * by[k]) / n}%;background:${SCOLOR[k]}"></span>`).join("")}</div>`;
}
function table(head, rows, num = []) {
  return `<div class="tbl"><table><thead><tr>${head.map((h, i) => `<th class="${num.includes(i) ? "num" : ""}">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.join("")}</tbody></table></div>`;
}
function breakdown(d, order, label) {
  const keys = order || Object.keys(d).sort((a, b) => d[b].n_catalogued - d[a].n_catalogued);
  return table(["", "Catalogued", "In corpus", "Words", "Authors in corpus", "Status"],
    keys.map((k) => {
      const v = d[k];
      if (!v) return `<tr class="empty-row"><td>${esc(label ? label(k) : k)}</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td class="num">0</td><td>no catalogue entries yet</td></tr>`;
      return `<tr><td>${esc(label ? label(k) : k)}</td><td class="num">${v.n_catalogued}</td><td class="num">${v.n_in_corpus}</td>
        <td class="num">${v.words.toLocaleString()}</td><td class="num">${v.authors_in_corpus}</td><td>${stack(v.by_status)}</td></tr>`;
    }), [1, 2, 3, 4]);
}

(async function () {
  const [cat, meta] = await Promise.all([fetch("data/catalogue.json").then((r) => r.json()), fetch("data/meta.json").then((r) => r.json())]);
  const t = cat.totals;
  const plab = Object.fromEntries(meta.periods.map((p) => [p.id, p.label]));
  const inMap = new Set(meta.works.map((w) => w.id));
  let h = `<h2 style="border-top:0">How complete is the corpus?</h2>
    <p>Every work the project has identified is listed here, whether or not its text could be used. Works enter the atlas only when a complete or partial digital text is available from a legally reusable source (currently Italian Wikisource). The rest are recorded with the reason, so that later batches can target the gaps. Period, movement and genre are conventional catalogue labels.</p>
    <div class="tiles">
      ${[[t.works_identified, "works identified"], [t.complete_texts, "complete texts in the atlas"], [t.partial_texts, "partial texts in the atlas"],
         [t.words_in_corpus.toLocaleString(), "words analysed"], [`${t.authors_in_corpus} / ${t.authors_identified}`, "authors in the atlas / identified"],
         [`${t.women_authors_in_corpus} / ${t.women_authors_identified}`, "women authors in the atlas / identified"],
         [t.metadata_only, "metadata-only entries"], [t.excluded_copyright, "excluded: copyright"],
         [t.excluded_source_or_quality, "excluded: no reliable source or unusable"], [t.pending, "pending acquisition"],
         [t.not_yet_researched, "catalogued, not yet researched"]].map(([v, k]) => `<div class="tile"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("")}
    </div>
    <div class="slegend">${STATUS.map(([k, l]) => `<span><i style="background:${SCOLOR[k]}"></i>${esc(l)}</span>`).join("")}</div>`;
  h += `<h2>By period</h2>${breakdown(cat.by_period, cat.periods_defined, (k) => plab[k] || k)}
    <p class="note">Periods without entries have not been researched yet (see the Phase 4 batch plan).</p>`;
  h += `<h2>By movement or tradition</h2>${breakdown(cat.by_movement)}`;
  h += `<h2>By genre</h2>${breakdown(cat.by_genre)}`;
  h += `<h2>By region</h2>${breakdown(cat.by_region)}`;
  h += `<h2>Catalogue</h2>
    <div class="controlsrow">
      <input type="search" id="q" placeholder="Search author, title, movement…" aria-label="Search the catalogue">
      <select id="fp" aria-label="Period"><option value="">All periods</option>${cat.periods_defined.filter((p) => cat.by_period[p]).map((p) => `<option value="${p}">${esc(plab[p])}</option>`).join("")}</select>
      <select id="fs" aria-label="Status"><option value="">All statuses</option>${STATUS.map(([k, l]) => `<option value="${k}">${esc(l)}</option>`).join("")}</select>
    </div>
    <div id="cat"></div>`;
  document.getElementById("doc").innerHTML = h;
  const draw = () => {
    const q = document.getElementById("q").value.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
    const fp = document.getElementById("fp").value, fs = document.getElementById("fs").value;
    const rows = cat.works.filter((w) => (!fp || w.period === fp) && (!fs || w.status === fs) &&
      (!q || `${w.author} ${w.title} ${w.movement || ""} ${w.genre || ""} ${w.region || ""}`.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").includes(q)));
    document.getElementById("cat").innerHTML = `<p class="note">${rows.length} of ${cat.works.length} entries.</p>` +
      table(["Author", "Work", "Date", "Period", "Movement / tradition", "Genre", "Words", "Status", "Note"],
        rows.map((w) => `<tr><td>${esc(w.author)}</td>
          <td>${inMap.has(w.id) ? `<a href="index.html#sel=w:${encodeURIComponent(w.id)}"><i>${esc(w.title)}</i></a>` : `<i>${esc(w.title)}</i>`}</td>
          <td class="num">${w.date ? `${w.date.from}–${w.date.to}` : ""}</td><td>${esc(plab[w.period] || w.period)}</td>
          <td>${esc(w.movement || "")}</td><td>${esc(w.genre || "")}</td><td class="num">${w.n_words ? w.n_words.toLocaleString() : ""}</td>
          <td><span class="st" style="background:${SCOLOR[w.status]}33">${esc(SLABEL[w.status] || w.status)}</span></td>
          <td>${esc(w.status_note || "")}</td></tr>`), [2, 6]);
  };
  ["q", "fp", "fs"].forEach((id) => document.getElementById(id).addEventListener("input", draw));
  draw();
})().catch((e) => { document.getElementById("doc").innerHTML = `<p>Could not load the catalogue: ${esc(e.message)}</p>`; });
