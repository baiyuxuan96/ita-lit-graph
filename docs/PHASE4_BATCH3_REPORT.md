# Phase 4, batch 3: Neoclassicism, Romanticism and Risorgimento (c. 1790–1861)

Date: 2026-12-02. Catalogue: `corpus/batches/romanticism.yaml`. Event log: `corpus/acquisition_log.jsonl`.

Computed results:
- `reports/validation.json`, `reports/comparability.json` and `reports/axes.json`;
- `reports/VALIDATION.md` and `reports/qa_romanticism.md`;
- `docs/COVERAGE.md`.

In this report, **computed** marks numbers produced by the pipeline. **Interpretation** marks readings of those numbers, which are always tentative.

## 1. Model versions before the batch

**Frozen.** The batch-2 models were frozen before refitting: global-v3 and baroque-enlightenment-v3 share the archive `data/archive/global-v3/` (inputs and e5 embeddings). The tests reproduce both from it.

**New live sets:**
- global-v4: every period, the default view;
- romanticism-v4: batch 3 only.

**Projections.** There is one per frozen global set, and every base check reproduces the frozen coordinates exactly (error 0):

| Projection | Works projected |
|---|---:|
| `later-into-medieval-v1` | 130 |
| `later-into-global-v2` | 83 |
| `later-into-global-v3` (new) | 39 |

## 2. Research and acquisition

- **Research.** I checked about 60 `Autore:` pages, including the `Opera:` pages that list several editions of one work, plus the structure and proofreading level of each candidate.
- **Editions chosen:**
  - Leopardi's *Canti* and *Operette* from Donati's edition (validated);
  - the 1840 *Promessi sposi*;
  - the 1802 *Ortis*.
- **Acquired: 39 works, 3,696,444 words.**

| Area | Works |
|---|---|
| Neoclassicism | Foscolo *Ortis*, *Sepolcri* and *Grazie*; Monti *Bassvilliana*; Pindemonte *Poesie campestri*; Alessandro Verri *Notti romane*; Cuoco *Saggio storico*; Da Ponte *Memorie* |
| Leopardi | *Canti*, *Operette morali*, *Zibaldone* (4,522 manuscript pages, 939,000 words), *Paralipomeni* |
| Manzoni | *Promessi sposi*, *Adelchi*, *Carmagnola*, *Inni sacri*, *Storia della colonna infame*, *Osservazioni sulla morale cattolica* |
| Verse | Pellico *Francesca da Rimini*; Grossi *Ildegonda*; Prati *Edmenegarda*; Diodata Saluzzo *Ipazia*; Giusti *Versi*; Porta *Poesie* (Milanese); Belli *Sonetti romaneschi* (2,007 sonnets) |
| Novels and tales | Grossi *Marco Visconti*; d'Azeglio *Ettore Fieramosca*; Tommaseo *Fede e bellezza*; Guerrazzi *L'asino*; Cantù *Novelle lombarde*; Percoto *Racconti*; Nievo *Confessioni* |
| Prose of ideas and memoir | Berchet *Lettera semiseria*; Pellico *Le mie prigioni*; Teotochi Albrizzi *Lettere*; Colletta *Storia del reame di Napoli*; Balbo *Speranze*; Mazzini *Doveri dell'uomo*; Gioberti *Rinnovamento*; Rosmini *Cinque piaghe* |

**Women authors in the atlas:** 14 (from 11). Saluzzo, Percoto and Teotochi Albrizzi are new.

**Catalogued without text (7):**
- Foscolo's sonnets and odes: only in an unproofread collection mixed with translations;
- Guerrazzi's *Assedio di Firenze* and Gioberti's *Primato*: not on it.wikisource;
- Turrisi Colonna, Milli and Guacci: their author pages list no texts;
- Tempio (Sicilian): his author page lists no texts.

**Moved to batch 4 by date:** Settembrini's *Ricordanze*, Belgioioso's essay on the condition of women, and De Sanctis's *Storia della letteratura italiana*.

## 3. Data quality: problems found and fixed

| Problem | Fix |
|---|---|
| Belli's sonnets are standalone pages linked from year pages, so the tree crawler found 0 words. | New crawl mode `linked`: index subpages are read in natural order and the pages they link are followed in link order (`acquire.crawl_linked`; unit test). |
| Each title of a Belli sonnet sequence shows the whole sequence, so sequences were repeated (28 QA duplicates). | Extraction keeps the first of several identical sections in a work and logs the rest (`duplicate_leaves_dropped`: 16 for Belli). |
| Four *Zibaldone* pages (202, 279, 435, 520) repeat the previous page at source. | Excluded in the recipe. |
| Typographic-apostrophe twins of pages in Leopardi's *Operette* and Pindemonte. | Excluded in the recipes. |
| **The spelling rules rewrote dialect.** Normalisation v1 turned romanesco *fijjo* into *fiiio* (4,771 times in Belli) and dropped Milanese initial *h* (633 times in Porta). It had also applied to the batch-2 dialect works. | Normalisation v2: works flagged `dialect` get only character-level rules (apostrophes, accents, diaeresis). Other texts are unchanged; 2,241 segments were re-embedded. Frozen sets keep their archived text and embeddings. |
| Untranscribed scan pages: *Marco Visconti* chapters XVI–XXXI (about 150 pages), Balbo chapter VIII, five empty cantos of Saluzzo. | Stripped and logged at extraction; works flagged `partial`. |

**Accepted flags:**
- the *Zibaldone*'s numeric cross-references, which are Leopardi's own;
- the "Introduzione" sections of Manzoni, Pellico, Guerrazzi and Cuoco, which are the authors' own text.

**Batch-level exclusion.** "Introduzione" is not excluded across this batch, unlike batches 1 and 2. In this period it is usually the author's text.

## 4. Results (computed)

### Corpus and fit
- 163 works, 12,497,372 words, 36,352 segments, 26,460 passages.
- Explained variance of the first three axes:
  - global-v4 A: 19.2 / 11.1 / 7.0%;
  - global-v4 B: 5.8 / 3.3 / 2.6%;
  - romanticism-v4 A: 19.6 / 9.8 / 7.1%.

### What adding the batch changed
On the works the versions share:

| Comparison | Model | Mantel ρ | 5-NN Jaccard |
|---|---|---:|---:|
| global-v3 vs global-v4 (124 works) | A | 0.999 | 0.94 |
| global-v3 vs global-v4 (124 works) | B | 0.999 | 0.92 |
| global-v2 vs global-v4 (80 works) | A | 0.991 | 0.84 |
| global-v2 vs global-v4 (80 works) | B | 0.999 | 0.89 |

The earlier works' structure is stable.

### Projection agreement
Each projected work's nearest frozen-set work, read on the frozen axes, compared with the same in global-v4:

| Projection | A | B |
|---|---:|---:|
| into global-v3 | 95% | 90% |
| into global-v2 | 89% | 86% |
| into medieval-v1 | 70% | 79% |

### Period structure
- Style axis 3 has period η² 0.40 (0.36 in v3, 0.28 in v2), date ρ +0.61 and edition year ρ −0.33.
- The semantic axes have η² < 0.06.
- Clustering recovers form (A: ARI 0.55) and genre (0.24); period recovery is weak (A: ARI 0.10, null 95th percentile 0.02; B: 0.007).

### Stability
- **Removing one author at a time changes little.** All authors have 5-NN Jaccard ≥ 0.98 except Goldoni (0.94 in A). Manzoni and Leopardi are 0.98–0.99.
- **UMAP:** work-level stability across seeds is 0.66; trustworthiness is 0.88, against 0.77 for 3D PCA.

### Pre-registered pairs
21 pairs were fixed before acquisition. Each figure is the rank among 162 neighbours in three models: style / meaning / bag-of-words.

**Within the period** (13 pairs):

| Pair | Ranks | Result |
|---|---|---|
| *Adelchi* → *Carmagnola* | 1/1/1 | recovered |
| *Morale cattolica* → Rosmini | 1/1/1 | recovered |
| *Promessi sposi* → *Marco Visconti* | 3/3/3 | recovered |
| *Fieramosca* → *Marco Visconti* | 1/3/2 | recovered |
| Balbo → Gioberti | 18/1/1 | recovered in meaning and bag-of-words |
| Mazzini → Gioberti | 17/2/3 | recovered in meaning |
| Cuoco → Colletta | 22/2/5 | recovered in meaning |
| Pellico → Da Ponte | 7/2/1 | recovered in meaning and bag-of-words |
| Porta → Belli | 55/1/29 | recovered in meaning only |
| Pellico's *Francesca* → *Carmagnola* | 8/4/9 | weaker |
| *Operette* → *Zibaldone* | 8/7/4 | weaker |
| *Promessi sposi* → *Colonna infame* | 2/35/4 | style only |
| *Ildegonda* → *Edmenegarda* | 66/11/1 | bag-of-words only |

**Across periods** (8 pairs). Mostly not recovered in style; some are recovered in meaning:

| Pair | Ranks | Result |
|---|---|---|
| *Canti* → Petrarca's *Canzoniere* | 62/1/37 | meaning only |
| Colletta → Guicciardini | 21/2/9 | meaning only |
| Nievo → Carlo Gozzi's *Memorie* | 22/4/15 | meaning only |
| Foscolo's carmi → Parini | 14/8/8 | not recovered |
| Giusti → Parini | 19/9/31 | not recovered |
| Monti → Dante's *Commedia* | 16/23/31 | not recovered |
| *Paralipomeni* → Tassoni | 57/13/11 | not recovered |
| *Operette* → Galileo's *Dialogo* | 30/85/65 | not recovered |

### Axes
Interpretations are in `config/axis_interpretations.yaml`.
- **A PC1:** verse ↔ prose (verse share −0.82).
- **A PC2:** lyric ↔ dramatic dialogue.
- **A PC3:** date and edition entangled; no interpretation.
- **B PC1:** verse and love lyric ↔ history and politics.
- **B PC2:** reflective and doctrinal prose (philosophical +0.71).
- **B PC3:** no interpretation.

## 5. Interpretation (tentative)

- **Style models group works within a period better than across periods.** Style ranks for cross-period pairs are mostly 14–62, while within-period pairs are often 1–3. Together with the growing period share of style axis 3 (η² 0.28 → 0.36 → 0.40), the stylistic features increasingly encode the language and editorial conventions of each century. This is expected for features based on frequent words and character n-grams. Long-range stylistic comparison should therefore use the period models or the projections into frozen sets, not raw distances in the global model.
- **Meaning models link across centuries better than style models do.** Leopardi's *Canti* → Petrarca is rank 1 in meaning, and Colletta → Guicciardini is rank 2.
- **The dialect poets sit nearest each other by meaning.** Porta and Belli are mutual nearest neighbours, followed by Basile and the Tuscan comic poets (Berni, Angiolieri). Since normalisation no longer garbles their spelling, this plausibly reflects the comic-realist tradition as well as dialect. The two cannot be separated with these models.
- ***Operette* → Galileo is not recovered.** Leopardi's *Operette* sit with Machiavelli and Galiani in style and with Leonardo and Bartoli in meaning. The expectation came from Leopardi's admiration of Galileo's prose and is not supported here.

## 6. Limitations and open items

- **Partial or unproofread works.** Four works are partial: *Marco Visconti*, Saluzzo, and to a small extent Balbo, plus Muratori from batch 2. Five works of this batch rest on unproofread (25%) transcriptions.
- **The *Zibaldone* is a notebook, not a work for publication.** It contributes 4,522 sections, about a quarter of all sections in the corpus. In the fits it weighs as one work.
- **Web data.** It is now 110 MB on disk across eight model versions. The atlas loads about 13 MB for the shared files plus the version being viewed, but `sections.json` (10.6 MB) grows with every batch and should be split per set before public deployment.
- **Sources.** Only it.wikisource is used. The gaps for Romantic women poets cannot be filled from it.
