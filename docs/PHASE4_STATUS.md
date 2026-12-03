# Phase 4 status and resume point

Last updated: 2026-12-03. Event-level history: `corpus/acquisition_log.jsonl` (one JSON line per acquisition event).

## Batches

| # | Batch file | State | Works catalogued | In atlas | Next action |
|---|---|---|---:|---:|---|
| 0 | `corpus/manifest.yaml` (medieval) | complete; frozen as `medieval-v1` | 49 | 33 | — |
| 1 | `corpus/batches/renaissance.yaml` | **complete, integrated** | 57 | 47 | fill gaps from other sources (see below) |
| 2 | `corpus/batches/baroque-enlightenment.yaml` | **complete, integrated** (report: `PHASE4_BATCH2_REPORT.md`) | 57 | 44 | fill gaps from other sources (see below) |
| 3 | `corpus/batches/romanticism.yaml` | **complete, integrated** (report: `PHASE4_BATCH3_REPORT.md`) | 46 | 39 | fill gaps (Romantic women poets) from other sources |
| 4 | `corpus/batches/realism-decadentism.yaml` | **complete, integrated** (report: `PHASE4_BATCH4_REPORT.md`) | 57 | 52 | fill gaps (Di Giacomo, Fucini, Serao's *Paese di cuccagna*) from other sources |
| 5 | `corpus/batches/early-20th.yaml` | **complete, integrated** (report: `PHASE4_BATCH5_REPORT.md`) | 49 | 33 | 11 authors excluded by copyright; Papini and Buzzi free on 1 January 2027 |
| 6 | `corpus/batches/interwar.yaml` | **complete, integrated** (report: `PHASE4_BATCH6_REPORT.md`) | 55 | 34 | 11 works excluded by copyright; Alvaro free on 1 January 2027; three Pavese novels left for a post-war batch |

## Open items from batch 1

- Gaps with no text on it.wikisource: Ruzante, Burchiello, Tullia d'Aragona, Chiara Matraini, Laura Battiferri, Moderata Fonte (*Il merito delle donne*). Before using any other source, check and record its terms (`PHASE4_STRATEGY.md` §3).
- Deferred: Vasari's *Vite* (sub-batch 1b; on Wikisource, 1550 and 1568 editions); Caro's *Eneide* (policy on translations).
- Accepted data-quality items: the editor's chapter summaries in the *Galateo*; short poems and scenes (see `reports/qa_renaissance.md`).
- Unresolved analytical question: whether the *Hypnerotomachia*'s semantic neighbours (love lyric) reflect content or Latinate spelling.

## Open items from batch 2

- Gaps with no usable text on it.wikisource: *Il Caffè*, Gasparo Gozzi's *Osservatore*, Tesauro, Chiabrera's *Rime*, Segneri (no Baroque preaching in the corpus), Salvator Rosa, Della Valle, Cortese, Sarrocchi, Giannone, Baretti's *Frusta*, Bergalli, Pallavicino.
- Partial at source: Marinella (Part I, ch. I-V), Boccalini, Muratori's *Cristianesimo felice*. Six works rest on unproofread (25%) transcriptions (flag `unproofread`).
- Analytical: semantic neighbours of dialect works (Basile, Goldoni's Venetian plays, Meli) follow their language/spelling; UMAP work-level seed stability fell to 0.65; style axis 3 mixes date and edition conventions (η² period 0.36).
- Web data is 61 MB (six model sets): needs compression or lazy loading before public deployment.

## Open items from batch 3

- Gaps: Foscolo's sonnets and odes (only in an unproofread mixed collection), Guerrazzi's *Assedio di Firenze*, Gioberti's *Primato*, Turrisi Colonna, Milli, Guacci, Tempio.
- Partial at source: *Marco Visconti* (chapters XVI-XXXI largely untranscribed), Saluzzo's *Ipazia* (5 of 10 cantos), Balbo (chapter VIII).
- Analytical: style models now group by period more than before (style axis 3: period η² 0.40, date ρ +0.61); cross-period stylistic comparison should use period sets or projections. Dialect works (now normalised with character rules only) cluster together in meaning.
- Web data: 110 MB on disk across eight model sets; `sections.json` (10.6 MB, loaded at start) should be split per set before public deployment.

## Open items from batch 4

- Gaps: Serao's *Il paese di cuccagna*, Zanella's *Versi*, Lombroso's *L'uomo delinquente*, Di Giacomo, Fucini (no Neapolitan or Tuscan dialect verse).
- At source: Pascoli's "Il compagno dei taglialegna" shows the text of another poem (missing from the corpus). Three works unproofread (Stecchetti, Neera, Giacosa). Several texts come from later printings (*Senilità* is the 1927 revision).
- Analytical: meaning axis 2 of global-v5 separates the 19th-century novel of private life from treatises and correlates +0.82 with date within narrative prose; whether this is subject matter or the encoder's response to modern Italian is undecided. UMAP work-level seed stability fell to 0.56.
- Web data: 153 MB on disk across ten model sets; `sections.json` (11.8 MB, loaded at start) should be split per set before public deployment.

## Open items from batch 5

- Copyright: Palazzeschi, Ungaretti, Saba, Rebora, Aleramo, Papini, Govoni, Moretti, Soffici, Sbarbaro, Jahier excluded (died 1956 or later). Papini and Buzzi become free on 1 January 2027.
- Gaps: *Zang Tumb Tuuum*, Slataper's *Il mio Carso*, Boine; *Mafarka* only in Italian translation (not used).
- At source: *Così è (se vi pare)* and Michelstaedter's *Persuasione* unproofread (25%). *Serafino Gubbio* is the 1925 revision.
- Analytical: *Liolà* (Sicilian) is placed by language, far from Pirandello's Italian works. Meaning axis 2 (treatise ↔ novel of private life) levels off after about 1880: 1900s novels score like Realist ones. UMAP work-level stability rose to 0.69.
- Web data: 191 MB on disk across twelve model sets; `sections.json` (12.2 MB, loaded at start) should be split per set before public deployment.

## Open items from batch 6

- Copyright: Alvaro, Moravia, Montale, Quasimodo, Gatto, Silone, Gadda, Vittorini, Ginzburg, Pratolini, Fenoglio excluded (died 1956 or later). Alvaro becomes free on 1 January 2027. Verse is thin: Pavese's *Lavorare stanca* is the only interwar verse work (no Hermeticism).
- Gaps: Gramsci's *Lettere dal carcere*, Croce's antifascist manifesto, Gobetti's *Rivoluzione liberale*, Rosselli's *Socialismo liberale*, Pozzi, Drigo's *Maria Zef* (not on it.wikisource); Matteotti's 1924 speech excluded on quality (stenographic record with interjections). Gramsci: Quaderno 1 only.
- At source: Ojetti and Gramsci unproofread (25%). Several texts come from later editions (Pirandello's *Maschere nude* 1965, *Romanzi* 1961 for Pavese, Calvino's 1967 edition of Pavese's poems).
- Post-war: *Il carcere*, *La casa in collina*, *La luna e i falò* are catalogued (metadata only, period `postwar`) for a later batch.
- Analytical: meaning axes 1 and 2 of global-v7 explain almost the same variance (4.8% vs 4.7%); the plane is stable under bootstrap, the single axes are not (congruence 0.88 / 0.87). Read them as a pair. Meaning axis 2 stays level after about 1880 (interwar novels score like Realist ones). Projections of interwar works into the oldest sets agree less in meaning than in style (medieval-v1: B 41%, A 50%).
- Web data: 231 MB on disk across fourteen model sets. `sections.json` was split on 2026-12-03 (below).

## Web data layout (2026-12-03)

`sections.json` (12.5 MB) was split by content rather than per set: the default view (global-v7) contains every section, so a per-set split would save nothing there. The index loaded at start is now 3.0 MB (id, work, label, words, form, lexicon indicators). Excerpts, source links and quality are in 282 files `web/data/sections/<work>.json` (10.3 MB in all), fetched the first time a section of that work is opened; the largest is the *Zibaldone* (2.4 MB), then Belli (1.1 MB). Assets are at `?v=19`. Still loaded at start or on set change and worth reducing before public deployment: `meta.json` (7.9 MB) and each set's `neighbours_sections.json` (8.6 MB for global-v7).

## Model sets in use

| Set | Kind | Works | Results |
|---|---|---:|---|
| medieval-v1 | frozen (Phase 2) | 33 | `data/reductions/medieval-v1/`, inputs in `data/archive/medieval-v1/` |
| global-v7 | live, all periods (default view) | 282 | `data/reductions/global-v7/` |
| interwar-v7 | live, period (batch 6; no A-verse: only 2 verse works) | 34 | `data/reductions/interwar-v7/` |
| global-v6, early-20th-v6 | frozen before batch 6 (shared archive, with embeddings) | 248, 33 | `data/reductions/<set>/`, `data/archive/global-v6/` |
| global-v5, realism-decadentism-v5 | frozen before batch 5 (shared archive, with embeddings) | 215, 52 | `data/reductions/<set>/`, `data/archive/global-v5/` |
| global-v4, romanticism-v4 | frozen before batch 4 (shared archive, with embeddings) | 163, 39 | `data/reductions/<set>/`, `data/archive/global-v4/` |
| global-v3, baroque-enlightenment-v3 | frozen before batch 3 (shared archive, with embeddings) | 124, 44 | `data/reductions/<set>/`, `data/archive/global-v3/` |
| global-v2, medieval-v2, renaissance-v2 | frozen before batch 2 (shared archive, with embeddings) | 80, 33, 47 | `data/reductions/<set>/`, `data/archive/global-v2/` |
| later-into-medieval-v1 | projection (A, A-verse, A-prose, B) | 249 | `data/reductions/medieval-v1/<model>/projected_*` |
| later-into-global-v2 | projection | 202 | `data/reductions/global-v2/<model>/projected_*` |
| later-into-global-v3 | projection | 158 | `data/reductions/global-v3/<model>/projected_*` |
| later-into-global-v4 | projection | 119 | `data/reductions/global-v4/<model>/projected_*` |
| later-into-global-v5 | projection | 67 | `data/reductions/global-v5/<model>/projected_*` |
| later-into-global-v6 | projection | 34 | `data/reductions/global-v6/<model>/projected_*` |

Feature version 2 (accent folding) applies to v3 and later sets; normalisation version 2 (dialect works: character rules only) applies to the live corpus from batch 3. Before refitting with any further batch, freeze global-v7 and interwar-v7 (`docs/PIPELINE.md`, "Adding a batch", step 0) and add a projection into global-v7.

## How to resume

```powershell
.venv\Scripts\python -m atlante acquire <batch>        # only works not yet crawled; logged
.venv\Scripts\python -m atlante extract <work ids>
.venv\Scripts\python -m atlante.qa <batch>             # resolve every flag, re-acquire by id
.venv\Scripts\python -m atlante segment
.venv\Scripts\python -m atlante features
.venv\Scripts\python -m atlante embed                  # incremental
.venv\Scripts\python -m atlante reduce
.venv\Scripts\python -m atlante project
.venv\Scripts\python -m atlante.editions             # before validate (edition-year check)
.venv\Scripts\python -m atlante validate
.venv\Scripts\python -m atlante compare
.venv\Scripts\python -m atlante coverage
.venv\Scripts\python -m atlante.report
.venv\Scripts\python -m atlante export
.venv\Scripts\python -m pytest tests
```

Timings for batch 1 on this machine (RTX 5070 laptop GPU):

| Step | Time |
|---|---|
| Wikisource acquisition | about 2.5 hours (rate-limited) |
| segment, features, embed, reduce, project | about 12 minutes |
| validate | about 10 minutes |
| export | under 1 minute |
