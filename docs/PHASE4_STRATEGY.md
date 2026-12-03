# Phase 4 strategy — expanding the atlas to modern Italian literature

Date: 2026-12-02 · Status: plan adopted; batch 1 (Renaissance) in progress. Progress and the resume point are in [`PHASE4_STATUS.md`](PHASE4_STATUS.md); the catalogue-wide coverage is in [`COVERAGE.md`](COVERAGE.md).

This is an extension of the existing atlas, not a redesign. The pipeline, the three models, the hierarchy (work → section → passage/segment), the equal weighting of works and the separation of computed results from interpretation are all kept. Below are only the changes the expansion makes necessary, and why.

---

## 1. Starting point

| | Before Phase 4 |
|---|---|
| Corpus | 33 medieval works (c. 1220–1390), 1.93 M words, 4,205 sections; 2 works of the planned 35 unavailable |
| Source | it.wikisource only (CC BY-SA 3.0 / GFDL transcriptions of public-domain works) |
| Catalogue | one manifest (`corpus/manifest.yaml`) and one recipe file |
| Models | A, A-verse, A-prose, B, C fitted once on the whole corpus; outputs overwritten on refit |
| Embeddings | recomputed for every segment on every run |
| Atlas | one model set, dates 1200–1400 hard-coded in the filters |

What can be reused unchanged: the Wikisource client (rate-limited, cached, provenance-recording), the crawler and extractor, segmentation, the feature and embedding code, PCA/UMAP, validation logic, and the front end's interaction model.

## 2. Changes to the architecture

1. **Catalogue in batches.** `corpus/batches/<batch>.yaml` holds each batch's catalogue entries and Wikisource recipes; `atlante/corpus.py` merges them with the Phase 1–2 manifest. Medieval works always come first, so their segment identifiers never change.
   - Every entry has a **status**: acquired, partial, metadata_only, excluded_copyright, excluded_source, excluded_quality, pending or not_attempted.
   - Every entry has a reason when it is not in the corpus.
   - Metadata-only entries are first-class: they appear in the coverage report and the catalogue, never on the map.
2. **Persistent acquisition log.** `corpus/acquisition_log.jsonl` gets one line per acquisition event (time, work, batch, pages, missing pages, failures). `python -m atlante acquire` skips works already crawled, so an interrupted batch resumes where it stopped.
3. **Incremental embeddings.** Each embedding array has an `.ids.json` file recording the segment id and a hash of its text for every row. New batches embed only new or changed segments. Only the production encoder (e5-large) is kept up to date; the Phase 2 encoder comparison is archived and can be re-run with `embed compare`.
4. **Model sets and versioning** (§5). Results live in `data/reductions/<set>/<model>/` with a `model_set.json` manifest. The manifest records the works, a content hash of the corpus, the hashes of all configuration files and the creation time. Nothing is overwritten by another set.
5. **New stages:**
   - `project`: projects later texts into frozen sets;
   - `compare`: comparability across sets, plus axis descriptions for every set;
   - `coverage`: the coverage report.

   Full order: acquire → extract → segment → features → embed → reduce → project → validate → compare → coverage → export.

## 3. Sources and their legal status

The principle: **a text enters the corpus only if the work is in the public domain in Italy and the digital transcription may be downloaded, processed and (at least in excerpts) redistributed**. Visibility online is not enough. Access controls are never bypassed, and nothing is scraped against a site's terms.

| Source | What it offers | Status for this project |
|---|---|---|
| **it.wikisource** | Proofread transcriptions with declared editions, API access | **In use.** Transcriptions are CC BY-SA 3.0 / GFDL (attribution, share-alike). The API is used within Wikimedia's rate limits. |
| Liber Liber (Progetto Manuzio) | Large Italian collection, many 19th–20th c. texts | **To verify per text** before use: licences and conditions differ between texts and editions. |
| Project Gutenberg | Italian texts, mostly 19th c. editions | **Candidate.** PG texts are public domain in the US; each must also be public domain in Italy. PG trademark terms apply to redistribution of PG-branded files, not to the underlying public-domain text. |
| Biblioteca Italiana (BibIt) | TEI-encoded literary texts | **To verify:** terms of reuse and bulk download must be checked first. |
| Internet Archive | Scans and OCR of old printed editions | **Candidate for gaps** (e.g. Ruzante, Moderata Fonte). Rights per item; OCR quality must be checked; the quality gate (§6) applies. |
| HathiTrust | Scans with rights determinations | **Only full-view, public-domain items,** within the access terms (bulk access through the HathiTrust Research Center). |
| Gallica (BnF) | Scans, some Italian imprints | **Candidate.** Non-commercial reuse is permitted with attribution under BnF's terms; OCR quality varies. |
| Google Books | Public-domain scans | **Manual, per-book only.** Automated querying is not permitted by the terms of service, so it is not used for bulk acquisition. |
| Europeana | Aggregator | **Rights statement per item;** used only for discovery. |
| OVI, DanteSearch | Medieval corpora | **Search access only,** no text download; possible gold data for POS evaluation (Phase 1 plan). |

Only it.wikisource has been used so far. Every other source must be checked, and the check recorded in the catalogue entry, before its first text is used.

## 4. Copyright rules

- **Works:** in Italy, copyright lasts 70 years after the author's death, counted from 1 January of the following year (L. 633/1941, art. 25). As of 2026, works by authors who died before 1956 are public domain; on 1 January 2027 this extends to deaths in 1956 (e.g. Corrado Alvaro, Giovanni Papini). Anonymous works, posthumous works, translations, co-authored works and works by authors who died in war are each checked individually.
- **Editions:** critical and scholarly editions of public-domain works carry a separate 20-year right (art. 85-quater), so the edition behind a transcription is recorded (`corpus/editions.json`). The atlas shows excerpts of at most 60 words plus links, pending a qualified check of the modern critical editions.
- **Transcriptions:** each source's licence (CC BY-SA for Wikisource) is recorded and respected: attribution on every page, share-alike for any redistributed text.
- **Analysis versus redistribution:** computing features from a text and redistributing the text are distinct. The project redistributes only excerpts, computed values and links.
- **Protected works** are catalogued (metadata only, status `excluded_copyright`) with the date they are expected to enter the public domain, never acquired.
- **No fixed 1945 cutoff:** each author is assessed individually. The table below lists the authors named in the Phase 4 brief whose works are still protected or become free soon; it is a planning aid, and each work is still checked when catalogued.

| Author (death) | Status in 2026 |
|---|---|
| Ada Negri (1945), Marinetti (1944), D'Annunzio (1938), Pirandello (1936), Deledda (1936), Svevo (1928), Tozzi (1920), Campana (1932) | public domain |
| Cesare Pavese (1950) | public domain since 2021 |
| Corrado Alvaro (1956) | public domain from 1 January 2027 |
| Umberto Saba, Clemente Rebora (1957) | from 2028 |
| Sibilla Aleramo (1960) | from 2031 |
| Beppe Fenoglio (1963) | from 2034 |
| Elio Vittorini (1966) | from 2037 |
| Quasimodo (1968), Ungaretti (1970), Gadda (1973), Palazzeschi (1974), Gatto (1976), Silone (1978), Montale (1981), Moravia (1990), Pratolini (1991), Ginzburg (1991) | protected; metadata only |

## 5. Model versioning and historical comparability

Adding five centuries of text changes the feature distributions, so a PCA refitted on the larger corpus has different axes. Three kinds of model set are kept side by side (`config/model_sets.yaml`):

| Set | Fitted on | Use |
|---|---|---|
| `medieval-v1` (frozen) | the 33 medieval works, Phase 2 features | The validated Phase 2 results, unchanged. Inputs archived in `data/archive/medieval-v1/`. |
| `global-v2` | every work, all periods | Long-range comparison: every work on the same axes. Default view. |
| `<period>-v2` | one period's works | The internal structure of a period. |

**Projection.** Later texts are placed into a frozen set with that set's own feature vocabulary, standardisation, block weights, length correction and PCA loadings (`atlante/project.py`). Before projecting, the stage reconstructs the frozen fit from the archive and asserts that it reproduces the archived coordinates. UMAP is not projected, because its out-of-sample transform does not preserve the global layout reliably.

**Comparing versions.** Coordinates from independently fitted models are never compared directly: signs, rotation and scale are arbitrary per fit. `atlante/compare.py` compares sets on their shared works through:
- Procrustes disparity of the aligned 3D layouts;
- Mantel correlation of full-space distance matrices;
- overlap of 5-nearest-neighbour lists;
- for projections, whether each projected work's nearest medieval work agrees with the global model.

**Trade-offs:**

| Approach | Gains | Loses |
|---|---|---|
| Refit on the complete corpus (global) | One coordinate system for all periods | The axes change at every batch, so positions cannot be compared with earlier versions. The axes also follow the largest cross-period differences, which may include language change and editorial spelling. |
| Project into a frozen model | Stable axes; new texts are directly comparable with validated results | Anything that only varies among the new texts is invisible; the frozen vocabulary was chosen on older texts. |
| Period models | Each period's own structure | No common coordinates across periods. |
| Neighbour and distance comparison | Valid across any fits | Says nothing about absolute positions. |

The atlas keeps all of them. Every view states which set it shows, and the method page reports the comparability numbers.

**Feature vocabulary.** In v2, the most-frequent-word and character-n-gram lists are chosen on the whole current corpus, with equal weight per work and present in at least a third of works. The medieval-v1 vs medieval-v2 comparison isolates the effect of this choice.

## 6. Period-specific adaptations

| Issue | Decision |
|---|---|
| **Spelling** | The orthographic normalisation rules (v1) already cover Renaissance printing conventions: etymological h, et/&, -tia/-tione, ph/th, j/y, u/v. They are kept unchanged, which keeps medieval texts and their cached embeddings identical. Per-work normalisation logs show how much each new text is changed. Batch 2 (17th–18th c.) showed that the existing rules already handle -j plurals (j→i), apostrophes and acute accents on i/u/a/o in the *normalised* text. The remaining problem was in the *stylistic* features, which use original spelling: editors mark final stressed vowels differently (più/piú, perché/perchè). From feature version 2 (`features.fold_final_accents`, global-v3 onwards) word-final accents are read as one form for the style features; frozen sets keep version 1, and projections into them use version 1. |
| **Heavily Latinised or macaronic texts** | Latinised vernacular (*Hypnerotomachia Poliphili*) is included and flagged `heavily_latinised`, because its position may reflect Latin vocabulary. Macaronic Latin (Folengo) is outside the vernacular scope and catalogued metadata-only. |
| **Dialect literature** | Included when the text is good (e.g. Ruzante, once a source is found). The modern embedding model may place dialect texts by spelling; the warning shown for Bonvesin and Giacomino applies. |
| **Theatre** | Speaker names and stage directions are part of the printed text on Wikisource. They are kept in the text; the effect of removing them on Model A is an open check. |
| **OCR quality** | Wikisource texts are proofread. Texts from scan-based sources (Internet Archive, Gallica) will need a quality gate before analysis: share of non-dictionary tokens and of broken words, compared with a proofread reference. |
| **Embedding model** | e5-large is kept for all periods, so the global set has one semantic space. Candidates for historical Italian (e.g. encoders trained on historical corpora) will be evaluated with the Phase 2 procedure (`embed compare`) once the corpus spans enough periods. |
| **Probe lexicons** | Written for medieval texts. They remain interpretive aids (tier I); their coverage of later vocabulary has not been re-checked. |

## 7. Atlas changes

- A **version selector** (model sets) and display of **projected** texts (◆) in frozen sets.
- **Filters:** period, genre group, movement or tradition, author, date range.
- **Colour** by period as well as genre, form, date and lexicons.
- **Chronology:** a time-window slider with a play button and an optional cumulative mode. Works outside the window turn grey; positions never move.

  Animated transitions *between* period models are not offered, because consecutive frames would interpolate between unrelated coordinate systems and suggest movement that is not in the data. Movement through time is shown by the window moving over one fixed model.
- **Cross-period relationships:** in the global set, each work's nearest works in every other period, computed in the full space.
- **Coverage page:** totals, breakdowns by period, movement, genre and region with status bars, and a searchable catalogue that includes works not in the atlas and the reason.

## 8. Batches

| # | Batch | Approx. range | State |
|---|---|---|---|
| 1 | Humanism and Renaissance | 1400–1600 | in progress (this phase) |
| 2 | Baroque, Arcadia and Enlightenment | 1600–1790 | planned |
| 3 | Neoclassicism, Romanticism, Risorgimento | 1790–1861 | planned |
| 4 | Realism, Verismo, Decadentism, Symbolism | 1861–1915 | planned |
| 5 | Avant-gardes and early Modernism | 1900–1920 | planned |
| 6 | Interwar period and Second World War | 1920–1945 | planned; copyright-limited |

Each batch follows the same steps:
1. Research the period and its authors.
2. Search Wikisource (authors, titles) and, where needed, the other sources.
3. Write the batch file, with statuses and reasons.
4. Acquire (logged).
5. Extract, check for paratext, segment.
6. Features, embeddings (incremental), reduce: global, the new period set, and projections.
7. Validate and compare.
8. Coverage, export, browser check, report.

A batch is not closed while it has unresolved data-quality problems, but edge cases (single pages, rare markup) are recorded and deferred rather than blocking the batch.

**Prioritisation within a batch:**
1. Significance.
2. Availability of a complete, reliable text.
3. Legal status.
4. Diversity of genre, region, movement and gender.
5. Underrepresented traditions.
6. Transcription quality.

Breadth comes before depth: a new author and tradition is preferred to another work by an author already well represented, unless that work documents a change in the author's writing.
