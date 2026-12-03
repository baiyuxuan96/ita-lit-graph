/* Methodology page: every number is read from data/meta.json (export of the validation,
 * comparability and model files). The prose here describes method; it states no results of its own. */
"use strict";
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (x) => (100 * x).toFixed(1) + "%";
const MODELS = ["A", "A-verse", "A-prose", "B", "C"];

function table(head, rows, numCols = []) {
  return `<div class="tbl"><table><thead><tr>${head.map((h, i) => `<th class="${numCols.includes(i) ? "num" : ""}">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td class="${numCols.includes(i) ? "num" : ""}">${c ?? "—"}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

function validationBlock(v, m, title) {
  const wt = (id) => { const w = m.works.find((x) => x.id === id); return w ? `${esc(w.author.split(" (")[0])}, <i>${esc(w.title)}</i>` : esc(id); };
  let h = `<h3>Do the models agree? (${title})</h3><p>Correlation between the work-to-work distance matrices (Mantel test, 999 permutations), and the share of each work's 5 nearest neighbours that two models have in common (Jaccard).</p>`;
  h += table(["Pair", "Mantel ρ", "p", "5-NN Jaccard"], Object.entries(v.model_comparison).map(([k, x]) => [esc(k.replace(/_/g, " ")), x.mantel_spearman, x.p, x.knn5_jaccard]), [1, 2, 3]);
  h += `<h3>Do clusters recover conventional labels? (${title})</h3><p>Agglomerative clusters of work positions (full space) compared with catalogue labels. ARI is 0 for chance agreement and 1 for perfect agreement; the last column is the 95th percentile of ARI when labels are shuffled.</p>`;
  const cl = [];
  for (const [mod, d] of Object.entries(v.clusters_vs_labels)) for (const [lab, x] of Object.entries(d)) cl.push([mod, esc(lab), x.n_clusters, x.ARI, x.NMI, x.ARI_null_p95]);
  h += table(["Model", "Label", "k", "ARI", "NMI", "ARI null 95th pct"], cl, [2, 3, 4, 5]);
  const nr = Object.entries(v.neighbour_rank_checks).filter(([, x]) => Object.values(x).some((y) => y != null));
  if (nr.length) {
    const cols = Object.keys(nr[0][1]);
    h += `<h3>Expected relationships (${title})</h3><p>${esc(v.neighbour_rank_note)} The pairs are ones literary history leads one to expect to be close; a low rank in one model and a high one in the other is often the interesting case.</p>`;
    h += table(["Pair", ...cols.map((x) => esc(x.replace(/_/g, " ")))], nr.map(([k, x]) => {
      const [a, b] = k.split(" -> ");
      return [`${wt(a)} → ${wt(b)}`, ...cols.map((c) => x[c])];
    }), cols.map((_, i) => i + 1));
  }
  h += `<h3>Does one author drive the map? (${title})</h3><p>Each listed author removed in turn, the model refitted, and the remaining works compared with the full model (Procrustes disparity of the 3D map: 0 means identical; neighbour overlap: 1 means identical).</p>`;
  const lo = [];
  for (const [a, d] of Object.entries(v.leave_one_author_out)) for (const [mod, x] of Object.entries(d)) lo.push([esc(a), mod, x.procrustes_disparity_3d, x.knn5_jaccard_full_space]);
  h += table(["Removed", "Model", "Procrustes (3D)", "5-NN Jaccard"], lo, [2, 3]);
  if (v.C) h += `<h3>UMAP stability (${title})</h3><ul>
    <li>Work-level 5-NN overlap across seeds: ${v.C.seed_stability_work_centroid_knn5_jaccard}</li>
    <li>Segment-level 10-NN overlap across seeds: ${v.C.seed_stability_segment_knn10_jaccard}</li>
    <li>Trustworthiness (k = 10): UMAP 3D ${v.C.trustworthiness_umap3d_k10}, PCA 3D ${v.C.trustworthiness_pca3d_k10}</li></ul>`;
  return h;
}

(async function () {
  const m = await (await fetch("data/meta.json")).json();
  const plab = Object.fromEntries(m.periods.map((p) => [p.id, p.label]));
  const cov = (k) => m.covariate_labels[k] || k;
  const g = m.validation, v1 = m.validation_medieval_v1;
  const c = (g || v1).corpus;
  let h = "";
  h += `<h2>What the map shows</h2>
  <p class="callout">Every position on the map is computed from the texts. Catalogue information (period, movement, genre, tradition, date, author) is used only to colour points, to filter them and to test the map afterwards, never to place them. Axis labels marked as <em>interpretation</em> are human readings of computed statistics, which are always shown beside them.</p>
  <p>The corpus has ${c.n_works} works (${c.n_words.toLocaleString()} words)${c.works_per_period ? `: ${Object.entries(c.works_per_period).map(([p, n]) => `${n} from ${esc(plab[p] || p)}`).join(", ")}` : ""}. They are divided into ${c.n_sections.toLocaleString()} sections (poems, cantos, novellas, chapters, scenes), ${c.n_segments.toLocaleString()} segments of at most about 600 words for the semantic models, and ${c.n_passages.toLocaleString()} passages of at least 300 words for the stylistic models. In every fit each work weighs the same, so very long works (Villani, Guicciardini) or prolific authors do not dominate the axes.</p>
  <p>Higher levels are averages of lower levels: a section's point is the mean of its segments or passages, and a work's point is the mean of all of them. For PCA this is exact; for UMAP it is only an approximation. Lists of nearest neighbours are always computed in the full feature or embedding space, not from the three plotted coordinates.</p>`;

  if (Object.keys(m.sets).length === 1) {
    const only = Object.values(m.sets)[0];
    h += `<h2>Model version</h2>
  <p>This site shows one model set, <strong>${esc(only.label)}</strong>: ${only.works.length} works, fitted on every period together, so that works from the origins to the 1940s are placed on the same axes. Its axes follow whatever varies most across the whole range, which can include language change and editorial spelling between centuries as well as literary differences. The project also keeps earlier frozen versions of the global model and models fitted on single periods; they are documented in the repository and not shown here. Use the year range in the sidebar to look at any span of time inside this single map: positions do not change when you filter.</p>`;
  } else {
  h += `<h2>Model versions</h2>
  <p>Adding centuries of literature changes the feature distributions, so a model refitted on the larger corpus has different axes. Rather than overwrite earlier results, the atlas keeps several <em>model sets</em> side by side (version menu on the map):</p>
  ${table(["Version", "Works", "Fitted on", "Status"], Object.values(m.sets).map((s) => [esc(s.label), s.works.length,
    s.periods === "all" ? "every period together" : esc((s.periods || []).map((p) => plab[p] || p).join(", ")),
    s.frozen ? "frozen (archived, never refitted)" : `fitted ${esc((s.created || "").slice(0, 10))}, corpus version ${esc(s.corpus_version)}`]), [1])}
  <ul>
    <li><strong>Global</strong> models place every period on the same axes, which is what makes long-range comparisons possible. Their axes follow whatever varies most across the whole range, which can include language change and editorial spelling between centuries as well as literary differences.</li>
    <li><strong>Period</strong> models are fitted on one period's works only. They show that period's internal structure, which the global axes can hide.</li>
    <li><strong>Frozen</strong> sets keep validated results unchanged. Later texts can be <em>projected</em> into them (◆ on the map) with the frozen model's own feature vocabulary, standardisation, length correction and loadings. The axes do not move, so positions stay comparable with the original results. The cost is that anything that only varies among the new texts is invisible on the old axes. UMAP is not projected.</li>
  </ul>
  <p><strong>Coordinates of different versions are never compared directly</strong>: each PCA or UMAP is a separate fit, with its own signs, rotation and scale. Versions are compared through quantities that survive refitting, computed on the works they share: correlation of distance matrices (Mantel), overlap of nearest-neighbour lists, and Procrustes disparity after optimal alignment.</p>`;
  }
  if (m.comparability) {
    const rows = [];
    for (const [mod, d] of Object.entries(m.comparability.comparisons)) for (const [k, x] of Object.entries(d)) {
      rows.push([mod, esc(k), x.n_common_works, x.procrustes_disparity_3d, x.mantel_spearman_full_space, x.knn5_jaccard_full_space]);
    }
    h += `<h3>How much do the versions differ?</h3>` + table(["Model", "Comparison", "Common works", "Procrustes (3D)", "Mantel ρ (full space)", "5-NN Jaccard"], rows, [2, 3, 4, 5]) +
      `<p class="note"><em>vocabulary</em>: same medieval works and method, but the most-frequent-word and character-n-gram lists are chosen on the whole corpus in v2 and on medieval works only in v1. <em>growth</em>: an earlier, frozen global model versus the current one, on the works they share (what adding a batch of later works changes). <em>refit_wider</em>: a period's works in its own period model versus in the current global model.</p>`;
    const pv = Object.entries(m.comparability.projection_vs_global || {});
    if (pv.length) {
      h += `<h3>Projection versus global model</h3><p>For each projected work: does its nearest work of the frozen set, on the frozen axes, match its nearest work among the same frozen-set works in the current global model (full space)?</p>` +
        table(["Projection / model", "Works", "Same nearest work", "Top-3 overlap (Jaccard)"], pv.map(([k, x]) => [esc(k), x.n_works, x.top1_agreement, x.top3_jaccard_mean]), [1, 2, 3]);
    }
  }

  h += `<h2>The models</h2>`;
  const st = m.sets[m.default_set];
  for (const k of MODELS) {
    const x = st.models[k];
    if (!x) continue;
    const ev = x.axes.filter((a) => a.explained_variance != null).slice(0, 3).map((a) => `${a.name} ${pct(a.explained_variance)}`).join(", ");
    h += `<h3>${esc(x.title)}</h3><p>${esc(x.method)}</p>
      <ul><li>In ${esc(st.label)}: fitted on ${x.n_fit_rows ? x.n_fit_rows.toLocaleString() + " " : ""}${esc(x.fit_on)} from ${x.n_works} works${x.n_features ? `; ${x.n_features} features after correlation pruning` : ""}${x.embedding_model ? `; embedding model ${esc(x.embedding_model)} on ${esc(x.text_version)} text` : ""}.</li>
      ${ev ? `<li>Variance kept by the first three axes: ${ev}.</li>` : ""}
      <li>Neighbours: ${esc(x.neighbour_space)}.</li>
      ${x.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>`;
  }
  h += `<h3>How to read the axes</h3><p>For each PCA axis the map panel shows the computed statistics: explained variance, the largest feature loadings (style models), loading stability over bootstrap resamples of works (Tucker congruence, where computed), and Spearman correlations of work positions with covariates that were not used to build the axis. Only correlations with |ρ| ≥ 0.35 and a 95% bootstrap interval excluding zero are listed. Covariates: ${Object.values(m.covariate_labels).map(esc).join(", ")}.</p>`;

  if (g && g.period_structure) {
    const ps = g.period_structure;
    const rows = [];
    for (const mod of ["A", "B"]) for (const [pc, x] of Object.entries(ps[mod])) rows.push([mod, pc.toUpperCase(), ...Object.values(x)]);
    h += `<h3>How much of the global axes is period?</h3><p>${esc(ps.note)}</p>` +
      table(["Model", "Axis", "η² period (works)", "η² period (units)", "ρ with date (works)"], rows, [2, 3, 4]);
  }

  h += `<h2>Validation</h2>`;
  const gl = m.sets[m.default_set] ? m.sets[m.default_set].label : m.default_set;
  if (g) h += validationBlock(g, m, gl);
  for (const [sid, v] of Object.entries(m.validation_sets || {})) {
    if (sid === m.default_set || !m.sets[sid]) continue;
    h += `<details><summary><strong>Validation of ${esc(m.sets[sid].label)}</strong> (archived when the set was frozen)</summary>${validationBlock(v, m, m.sets[sid].label)}</details>`;
  }

  h += `<h2>Corpus and sources</h2><p>All texts are transcriptions from it.wikisource.org (CC BY-SA 3.0 / GFDL) of works in the public domain. The edition is the one Wikisource declares for the text. The atlas shows only the opening ${m.build.excerpt_words} words of each section and links to the full text: the rights status of the modern critical editions behind some transcriptions has not been checked by a qualified person. Dates are conventional ranges from the catalogue. The <a href="coverage.html">coverage page</a> lists every catalogued work, including those not (yet) in the atlas and why.</p>`;
  h += table(["Author", "Work", "Period", "Date", "Words", "Sections", "Edition (as declared)"],
    m.works.map((w) => [esc(w.author), w.source_url ? `<a href="${esc(w.source_url)}" target="_blank" rel="noopener"><i>${esc(w.title)}</i></a>` : `<i>${esc(w.title)}</i>`,
      esc(plab[w.period] || w.period), `${w.date.from}–${w.date.to}`, w.n_words.toLocaleString(), w.n_sections, esc(w.edition || "(none declared)")]), [4, 5]);

  h += `<h2>Lexicon indicators (tier I)</h2><p>Hand-made word lists, matched as word prefixes on the normalised text and reported as hits per 1,000 words. They are interpretive aids, are open to criticism, and never influence positions. They were written for medieval texts; their coverage of later vocabulary has not been re-checked.</p><ul>`;
  for (const [k, x] of Object.entries(m.probe_lexicons)) h += `<li><strong>${esc(cov("probe_" + k))}</strong> <span class="lex">${x.stems.map(esc).join(", ")}</span></li>`;
  h += `</ul>`;

  h += `<h2>Known limitations</h2><ul>
    <li>"Original" text means the edition's text, which is usually already regularised by its editor. Punctuation is the modern editor's, and the stylistic models depend on it. Editorial habits differ between nineteenth- and twentieth-century editions, which can separate periods for editorial rather than literary reasons.</li>
    <li>The same spelling-normalisation rules are applied to every period; they target medieval and Renaissance printing conventions (etymological h, et, -tia/-tione, j/y).</li>
    <li>No part-of-speech or syntactic features yet: no tagger has been evaluated on Old or Renaissance Italian.</li>
    <li>The syllable counter is an orthographic approximation.</li>
    <li>The semantic embeddings come from a modern multilingual model. One artefact (segment length) was found and corrected; others, such as sensitivity to non-standard spelling, may remain.</li>
    <li>Work-level correlations have wide confidence intervals; they are always shown.</li></ul>`;

  h += `<h2>Build</h2><p class="note">Exported ${esc(m.build.date)} · pipeline config ${esc(m.build.pipeline_config_sha)} · model sets ${esc(m.build.model_sets_sha)} · normalisation rules ${esc(m.build.normalisation_sha)} · validation ${esc(m.build.validation_sha || "—")} (SHA-256 prefixes). The data files are written by <code>python -m atlante export</code>; the full reports are <code>reports/VALIDATION.md</code> and <code>docs/COVERAGE.md</code> in the repository.</p>`;
  document.getElementById("doc").innerHTML = h;
})().catch((e) => { document.getElementById("doc").innerHTML = `<p>Could not load data/meta.json: ${esc(e.message)}</p>`; console.error(e); });
