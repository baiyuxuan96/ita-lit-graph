# Phase 3 report — interactive MVP

Date: 2026-12-02 · Status: Phase 3 complete; the atlas runs locally on the real corpus data.

## 1. What was built

| Component | Result |
|---|---|
| Export stage | `python -m atlante export` (`atlante/export.py`) writes `web/data/` (about 7.3 MB of JSON): coordinates for 5 models at three levels, work and section neighbour lists, axis statistics, provenance and 60-word excerpts. |
| Front end | Static site in `web/`: `index.html` (the map) and `about.html` (method, validation, corpus). Plain JavaScript and Plotly.js 2.35.2 (WebGL `scatter3d`, from jsDelivr), with no build step. |
| Interpretation file | `config/axis_interpretations.yaml` holds every human-written axis label and model description, each with a status (`none` / `tentative`). It is kept apart from the computed statistics. |
| Tests | `tests/test_export.py` checks that exported coordinates equal `data/reductions/` (to 1e-3, after rounding), that neighbour lists are well formed, and that only excerpts are exported. 14 tests pass in total. |

The export stage computes no coordinates. It re-derives section-level neighbours in the same full spaces as the reduction stage and **asserts that its refit reproduces the stored stylistic coordinates** (difference < 1e-6) before writing anything.

## 2. Features of the atlas

- **Five views:**
  - A (style, all works);
  - A-verse and A-prose (style within one form);
  - B (meaning, PCA);
  - C (meaning, UMAP).

  Each view has a standing banner with its main caveats.
- **Three levels:**
  - works (large points, labelled);
  - sections (cantos, poems, novellas, chapters);
  - optionally, the analysis units themselves: passages in A, segments in B and C.
- **Axis choice** for the PCA views: any of PC1 to PC10 on x, y and z. Axis titles show the explained variance. They carry a label only where `axis_interpretations.yaml` has one, marked with `*`.
- **Axis panel**, separating what is computed from what is interpreted:
  - *Computed* (blue tag): explained variance, work-level covariate correlations with 95% bootstrap intervals (only |ρ| ≥ 0.35 with an interval excluding 0), bootstrap loading stability, and top feature loadings (A).
  - *Interpretation* (amber tag, with its status).
- **Colour by:**
  - conventional genre, grouped into 6 classes;
  - form;
  - conventional date;
  - any of the six tier-I lexicons.

  Every colour option says it is not used for placement. Clicking a genre in the legend isolates it.
- **Filters:** genre group and date range.
- **Search** over works and the 4,205 sections, by author, title, canto, novella and so on.
- **Information panel:**
  - **Work:** its computed position; nearest works in *style* (A) and *meaning* (B) side by side, both from the full space; lexicon indicators; catalogue data (marked "not used for placement"); declared edition, Wikisource link, licence and notes.
  - **Section:** the opening 60 words of the original text, a link to Wikisource, its position, and nearest sections in the full space (optionally other works only). The neighbours are numbered on the map.
- **Shareable state:** the URL hash keeps the model and the selection, for example `#m=B&sel=w:dante-commedia`.
- **Method page:** generated from `meta.json`, so it states no numbers of its own.
  - model descriptions;
  - the validation tables (Mantel, cluster ARI, expected-pair ranks, leave-one-author-out, confounds, UMAP stability);
  - the corpus table with editions;
  - the lexicon word lists;
  - limitations;
  - build hashes.
- **Light and dark themes** follow the system setting.
  - The categorical palette and the one-hue sequential ramp come from a validated accessible palette.
  - In dark mode the ramp is reversed so that low values fade into the background.
  - The layout works down to phone width: map first, no horizontal scroll.

## 3. Verification with the real data

The atlas was run in a browser on the exported corpus data.

| Area | Checked |
|---|---|
| Models and layouts | All five models load. Desktop (1440 px) and phone (375 px) layouts, both colour schemes. |
| Interaction | Clicking a point; the work panel (Commedia, Teseida, RVF); the section panel (Inferno IV). |
| Search | "inferno canto v" finds Canto V first; "decameron giornata prima novella prima" finds the right novella. |
| Colour and filters | Lexicon colouring, date filter (25 of 33 works for 1300–1400), and the genre legend. |

Problems found during testing and fixed:

- **Plotly not loading:** the cdnjs URL for Plotly 2.35.2 returns 404, so Plotly is loaded from jsDelivr (pinned).
- **Clicks not registering:** Plotly's 3D click event did not fire in the test browser. The page now also selects the hovered point on a press-and-release without drag; a drag still rotates the scene.
- **Truncated author names:** two entries in `corpus/manifest.yaml` contained unquoted commas inside YAML flow mappings. The Fiore's author read "Anonymous (attrib. Dante" and the minor stilnovisti entry was split into extra keys. Both are now quoted, and the Fiore row in `CORPUS_TABLE.md` is corrected. These names were not used in any computation, so no analysis result changes.
- **Compagni's edition string** in `CORPUS_TABLE.md` began with a parser artefact ("/Editore="); it now reads "M. Guigoni, Milano, 1860".
- **Map hiding the details (reported by the user as a freeze after clicking):** in windows narrower than 1100 px (including the desktop app's preview pane) the page could not scroll. The map overflowed onto the details panel, so a click selected the point but the details appeared hidden underneath, and the mouse wheel zoomed the map instead of scrolling the page. Medium and narrow windows now scroll normally; the map has a fixed height, and the details panel sits below it. A chip on the map names the selection, with "Details ↓" and clear buttons, and the panel has "↑ Back to map". The mouse wheel scrolls the page instead of zooming at these sizes.
- **Search ranking:** a short query term (the "v" of "canto v") matched inside other words, so Canto IV ranked above Canto V. Search now matches word prefixes and ranks exact words higher.

## 4. What the atlas deliberately does not do

- **No positions from catalogue data.** Labels only colour points.
- **No full texts.** Only excerpts plus links are shown, until the rights status of the modern critical editions is checked (Phase 2 report, §2).
- **No interpretation of unlabelled axes:**
  - Model A PC2 and PC3 (punctuation-driven);
  - Model B PC3 (unstable);
  - all axes of A-verse and A-prose, for which no covariate correlations have been computed yet;
  - UMAP, whose axes have no meaning.
- **No visual-distance "similarity".** Every similarity claim in the panels is a full-space neighbour list with its distance and the space it was computed in.

## 5. Limitations and next steps (Phase 4 candidates)

1. **Axis correlations for A-verse and A-prose.** Add them to `validate.py`, so that those views can carry computed descriptions like A and B do.
2. **Northern-dialect check for Model B.** Embed Bonvesin and Giacomino before and after a stronger normalisation, or with another encoder, before reading their semantic position.
3. **Remove the CDN dependency.** Plotly is loaded from a CDN; for an offline or archived release it should be vendored into `web/` (4.6 MB) with its licence (MIT).
4. **Model comparison view.** Two models side by side with linked selection. Today the panel only shows A and B neighbour lists side by side.
5. **Corpus expansion and tier-A features** (POS, syntax) as planned in Phase 1; the export and front end need no changes for more works.
6. **Rights check of the critical editions**, then a decision on showing full texts.
7. **Deployment:** the site is static and can be served from any static host once item 6 is settled.
