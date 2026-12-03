# Analysis pipeline

```powershell
.venv\Scripts\python -m atlante all                      # every stage, in order
.venv\Scripts\python -m atlante <stage> [work_id|batch ...]
.venv\Scripts\python -m atlante acquire renaissance      # acquire one batch (skips works already crawled)
.venv\Scripts\python -m atlante.qa renaissance           # data-quality scan of a batch -> reports/qa_<batch>.md
.venv\Scripts\python -m atlante.editions                 # edition provenance -> corpus/editions.json
.venv\Scripts\python -m atlante.report                   # reports/VALIDATION.md from the JSON reports
.venv\Scripts\python -m atlante embed compare            # re-run the encoder comparison (all candidates, no cache)
.venv\Scripts\python -m pytest tests
```

| Stage | Module | Input → output | Notes |
|---|---|---|---|
| acquire | `acquire.py`, `wikisource.py`, `corpus.py` | catalogue recipes → `data/raw/wikisource/*.json` (raw API responses with URL, time, SHA-256), `data/raw/crawl/<work>.json` (page tree); one line per event in `corpus/acquisition_log.jsonl` | Page lists from `list=allpages`; leaves rendered in batches of 15 within Wikimedia rate limits. Modes: `tree` (link order on internal pages, then any unlinked existing subpages in natural order), `subpages` (every subpage matching a pattern, in natural order: digits, Roman numerals, Italian ordinals), `pages`, `authors`. Without ids, only works not yet crawled are acquired. |
| extract | `extract.py` | → `data/texts/<work>/original.json` | Unit tree with verse/prose/heading blocks. Removes headers, navigation, page numbers, line numbers, footnote calls and editorial commentary, and logs what it removed. |
| segment | `segment.py`, `textutil.py` | → `normalised.json`, `data/units.parquet`, `data/segments.parquet`, `data/passages.parquet` | Spelling-only normalisation (`config/normalisation.yaml`, logged per unit). Works in catalogue order (medieval first), so earlier segment and passage ids never change when a batch is added. |
| features | `features.py` | → `data/features/*.parquet`, `feature_catalog.json` | Tier-M stylistic features on the **original** text; most-frequent-word and character-n-gram vocabularies chosen on the whole current corpus (equal weight per work). Tier-I probe lexicons on the normalised text, never used to place points. |
| embed | `embed.py` | → `data/embeddings/<model>/{original,normalised}.npy` + `.ids.json` | Production encoder (e5-large) only, **incremental**: vectors are reused for every segment whose id and text hash are unchanged. LSA baseline refitted on the whole corpus. |
| reduce | `reduce.py`, `analysis.py` | → `data/reductions/<set>/<model>/`, `<set>/model_set.json` | One fit per live model set in `config/model_sets.yaml` (global, per period). Frozen sets are never refitted. |
| project | `project.py` | → `data/reductions/<frozen set>/<model>/projected_<id>.{parquet,json}` | Places later texts into a frozen set with that set's own transformations; asserts first that the archived inputs reproduce the archived coordinates. |
| validate | `validate.py` | → `reports/validation.json` | Validation of the live global set (`default` in `config/model_sets.yaml`): Phase 2 checks, period structure, pre-registered neighbour pairs. Reports of frozen sets are archived with them (`data/archive/medieval-v1/reports/`, `data/archive/global-v2/reports/`). |
| compare | `compare.py` | → `reports/comparability.json`, `reports/axes.json` | Model sets compared on shared works (Procrustes, Mantel, k-NN overlap; projection vs global). Computed axis descriptions for every set. |
| coverage | `coverage.py` | → `reports/coverage.json`, `docs/COVERAGE.md` | Catalogue counts by status, period, movement, genre, region and author. |
| export | `export.py` | → `web/data/{meta,sections,catalogue}.json`, `web/data/sections/<work>.json`, `web/data/sets/<set>/…` | Repackages coordinates, neighbour lists, axis statistics and provenance per model set. Computes no coordinates; asserts that its refits reproduce the stored ones; refuses to write NaN or infinite values. Exports only a 60-word excerpt per section. `sections.json` is the index loaded at start (label, size, form, lexicon indicators); each section's excerpt, source link and transcription quality are in `sections/<work>.json`, fetched when a section of that work is opened. |
| site | `site.py` | `web/data/` → `site/` | Builds the public static site with one model set (default: the default set): the front end, that set's points and neighbours, `meta.json` reduced to it, the section index and detail files, the catalogue. Copies exported files only; computes nothing. Published to GitHub Pages by `.github/workflows/pages.yml` when `site/` changes on `main`. |

All parameters are in `config/pipeline.yaml`; model sets in `config/model_sets.yaml`; periods in `config/periods.yaml`.

## Adding a batch

0. Before refitting, freeze the current live sets so their results cannot be overwritten: `python -m atlante.versioning <global set> <period sets fitted with it>` (archives features, segments, passages, units and reports into `data/archive/<global set>/`), then `python -c "from atlante import versioning; versioning.archive_embeddings('<global set>')"` (archives the embedding rows, so the frozen set stays reproducible if a text is later corrected). Mark the sets `frozen: true` with `archive: <global set>` in `config/model_sets.yaml`, add the new live sets, and point a projection at the newly frozen global set.
1. Create `corpus/batches/<batch>.yaml` with `batch` (id, order, period, batch-level exclusions), `works` (catalogue entries; non-acquirable works with `status` and `status_note`) and `recipes` (Wikisource locations).
   Crawl modes: `tree` (linked subpages), `subpages` (numbered subpages matching `leaf_pattern`), `linked` (index subpages matching `index_pattern` that link standalone text pages, e.g. Belli's sonnets), `pages` (explicit titles), `authors` (standalone pages linked from `Autore:` pages). Works with several editions are listed on `Opera:` pages. Flag dialect works `dialect`: they are normalised with character-level rules only (normalisation v2). Verse plays typed as `<dl><dt>speaker</dt><dd>line</dd>` need `dl_verse: true` (each `<dd>` is a verse line), usually with `verse_only: true` to drop stage directions. Extraction stops at an apparatus heading (`STOP_HEADINGS` in `atlante/extract.py`: "Note", "Commento", "Varianti", "Annotazioni", "Apparato", "Altri progetti") only when the heading is the bare word or is followed by a preposition ("Note al testo", "Commento alla..."), so a title such as "Note di Serafino Gubbio" is kept.
2. `python -m atlante acquire <batch>`, then `extract <ids>`, then `python -m atlante.qa <batch>`. Fix recipes (exclusions, crawl mode) until every flag is resolved or accepted, re-acquiring the affected works by id.
3. `segment`, `features`, `embed` (incremental), `reduce`, `project`, then `python -m atlante.editions` **before** `validate` (the edition-year confound check reads `corpus/editions.json`), then `compare`, `coverage`, `python -m atlante.report`, `export`.
4. Write axis interpretations for the new global set in `config/axis_interpretations.yaml` from `reports/validation.json` and `reports/axes.json` (or leave them out: the atlas then shows computed statistics only), and re-run `export`.
5. Update `docs/PHASE4_STATUS.md` (resume point).

## Web atlas

The atlas in `web/` is a static site (HTML, CSS, JavaScript; Plotly.js 2.35.2 from jsDelivr): the map (`index.html`), the coverage page (`coverage.html`) and the method page (`about.html`). After `export`, serve the folder over HTTP:

```powershell
.venv\Scripts\python -m http.server 8765 --bind 127.0.0.1 --directory web
```

Then open http://127.0.0.1:8765/. `tests/test_export.py` checks that the exported coordinates of every set and projection match `data/reductions/`.
