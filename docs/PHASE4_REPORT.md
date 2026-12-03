# Phase 4 report — batch 1: Humanism and Renaissance

Date: 2026-12-02 · Status: batch 1 complete and integrated; batches 2–6 catalogued (planning entries) but not acquired. Strategy: [`PHASE4_STRATEGY.md`](PHASE4_STRATEGY.md). Resume point: [`PHASE4_STATUS.md`](PHASE4_STATUS.md). Numbers: [`reports/VALIDATION.md`](../reports/VALIDATION.md) (generated), [`COVERAGE.md`](COVERAGE.md) (generated), `reports/qa_renaissance.md` (generated).

Computed results are stated with their numbers. Interpretations are marked *tentative* and are also recorded in `config/axis_interpretations.yaml`.

---

## 1. What was added

| | Before | After batch 1 |
|---|---:|---:|
| Works in the atlas | 33 | **80** (33 medieval + 47 Renaissance) |
| Words analysed | 1.93 M | **6.26 M** |
| Sections / segments / passages | 4,205 / 6,237 / 4,031 | 7,866 / 17,503 / 12,986 |
| Authors in the atlas | 25 | 60 |
| Women authors in the atlas | 1 | 6 (Stampa, Colonna, Morra, Franco, Tornabuoni; Caterina da Siena) |
| Catalogue entries (all periods) | 49 | 172 (140 authors) |
| Model sets | 1 | 4 (medieval-v1 frozen, global-v2, medieval-v2, renaissance-v2) + 1 projection |

**The Renaissance batch: 47 works from 35 authors, all from it.wikisource** (public domain; transcriptions CC BY-SA 3.0 / GFDL):

| Group | Works |
|---|---|
| Chivalric and heroic poems | Pulci, *Morgante*; Boiardo, *Orlando innamorato*; Ariosto, *Orlando furioso*; Tasso, *Gerusalemme liberata*; Poliziano, *Stanze*; Alamanni, *La coltivazione* |
| Lyric | Lorenzo de' Medici; Bembo; Gaspara Stampa; Vittoria Colonna; Isabella di Morra; Veronica Franco; Michelangelo; Tasso; Berni |
| Satire and religious verse | Ariosto's *Satire*; Tornabuoni's *Laudi*; Savonarola's poems |
| Pastoral and prosimetrum | Sannazaro, *Arcadia*; Bembo, *Asolani*; the *Hypnerotomachia Poliphili* |
| Theatre | Tasso, *Aminta*; Machiavelli, *Mandragola*; Bibbiena, *Calandria*; Ariosto, *Lena*; Aretino, *Cortigiana* |
| Novella | Masuccio; Sabadino; Bandello; Straparola; Grazzini |
| Treatises, dialogues and thought | Alberti; Leonardo; Machiavelli, *Principe* and *Discorsi*; Castiglione; Bembo, *Prose*; Della Casa; Gelli; Aretino, *Ragionamenti*; Bruno, *Cena* and *Spaccio* |
| History and life-writing | Machiavelli, *Istorie*; Guicciardini, *Storia d'Italia* and *Ricordi*; Collenuccio; Cellini |

Ten more Renaissance entries are catalogued without text, each with its reason:
- **No text on Wikisource:** Ruzante, Burchiello, Tullia d'Aragona, Chiara Matraini, Laura Battiferri, Moderata Fonte.
- **Only in Trissino's reformed alphabet:** Trissino's main works.
- **Deferred:**
  - Vasari, *Vite*, because of its size;
  - Caro's *Eneide*, pending a policy on translations.
- **Outside the vernacular scope:** Folengo's macaronic Latin.

**Partial texts:**
- Lorenzo de' Medici: the *Rime* and *Rime spirituali* are not transcribed.
- Sabadino's *Porretane*: 2 novellas.
- Grazzini's *Cene*: the first supper only.

Women authors in the corpus rose from one to six. Four more women are catalogued as Renaissance gaps with no available text.

## 2. Infrastructure built (reusable for every later batch)

The architecture, the three models and the hierarchy are unchanged. The additions are listed below; details are in `PIPELINE.md`.

- **Batch catalogue** (`corpus/batches/*.yaml`, `atlante/corpus.py`): statuses with reasons, and metadata-only entries.
- **Persistent acquisition log** (`corpus/acquisition_log.jsonl`): an interrupted batch resumes where it stopped.
- **Crawler:**
  - natural ordering that handles digits, Roman numerals and Italian ordinals (*Notte decimaterza*);
  - recovery of subpages that a Wikisource page does not link;
  - a `subpages` mode for editions whose root page doesn't link the text.
- **Data-quality scan** (`atlante/qa.py`). It flags:
  - index pages, editorial headings, apparatus, numbers left in the text;
  - duplicated sections, prose left in verse-only works;
  - **subpages that exist on Wikisource but were not crawled**.
- **Incremental embeddings:** a per-segment id and text hash, so new batches embed only new text.
- **Model sets and versioning** (`config/model_sets.yaml`, `data/reductions/<set>/`, `model_set.json`); the Phase 2 results are frozen as `medieval-v1`, with their inputs archived.
- **Projection into frozen sets** (`atlante/project.py`): later texts are read on the frozen medieval axes with the frozen model's own transformations.
- **Comparability across sets** (`atlante/compare.py`), plus computed axis descriptions for every set. This closes the Phase 3 gap: the verse-only and prose-only views now have them too.
- **Coverage report** (`atlante/coverage.py`, `docs/COVERAGE.md`, and the atlas's coverage page).
- **Atlas:**
  - version selector, projected texts (◆);
  - filters for period, movement and author; colour by period;
  - chronology window with playback;
  - nearest works in other periods;
  - coverage page; method page rewritten for model versions.
- **Tests:** 20, including that the frozen set can be reproduced from its archive, the export matches the analysis outputs for every set and projection, the catalogue is consistent, and the natural ordering is correct.

### Data-quality problems found and fixed during the batch

The quality scan found problems that a word count alone would have missed:
- **Pages missed by the crawler:** Tasso's *Rime d'amore* (498 of 499 poems), Bandello (210 of 214 novellas), Straparola (61 of 74 tales), a book of the *Storia d'Italia*, scenes of the *Mandragola*, Leonardo, Bembo's *Prose*, Grazzini. Their editions do not link these pages from the work's own pages. Fixed in the crawler, and all ten works re-acquired. The scan now reports zero uncrawled pages.
- **Editorial material**, excluded by recipe:
  - index pages listing untranscribed poems (Lorenzo);
  - the editor's *Varianti* (Castiglione) and the modern introduction to Bruno's *Cena*;
  - bibliographic notes (Savonarola), editorial summaries (Leonardo);
  - cast lists, and a duplicated prologue song (*Mandragola*).
- **Accepted, not fixed:**
  - the 19th-century editor's chapter summaries inside the *Galateo* chapters;
  - genuinely short poems and scenes (Michelangelo, Tasso, Aretino).
- **A model-code bug:** neighbour lists asked for more neighbours than a small model had works, which put the work itself in its own list. Fixed. The export now refuses to write non-finite values.

## 3. Findings (computed), with tentative interpretation

### 3.1 The medieval results are stable

| Comparison (medieval works) | Style A: Procrustes / Mantel / 5-NN | Meaning B |
|---|---|---|
| medieval-v1 vs medieval-v2 (only the feature vocabulary differs) | 0.000 / 1.00 / 0.97 | identical by construction |
| medieval-v1 vs global-v2 (axes fitted on all 80 works) | 0.045 / 0.99 / 0.85 | 0.086 / 0.99 / 0.88 |

The v2 vocabulary shares 138 of 150 words and 287 of 300 character trigrams with v1. Among the new words is *nè*, the older editorial accent of *né*: a sign that editions' spelling enters the frequency vocabulary.

Fitting the axes on 80 works instead of 33 keeps the medieval distance structure almost intact (Mantel 0.99). Neighbour lists change somewhat (85–88% of 5-NN shared), because Renaissance works now compete as neighbours. **The Phase 2 conclusions hold in the larger model.**

### 3.2 The global model (global-v2, 80 works)

- **Style (A).**
  - PC1 (20.1%) is again verse versus prose: verse share −0.86, love lexicon −0.63; bootstrap congruence 0.99.
  - PC2 (10.4%) loads on punctuation and repetition. No interpretation.
  - PC3 (6.6%) is the only axis with a clear period component: period explains 28% of its work-level variance, and it correlates +0.46 with date and −0.43 with the year of the source edition. Date, period and editorial conventions are entangled on this axis, so **no literary interpretation is offered**.
- **Meaning (B).**
  - PC1 (5.9%) is again love lyric versus narration of events: love +0.66, verse +0.67, political −0.52.
  - PC2 (2.8%) correlates −0.72 with the philosophical lexicon. Its negative end holds reflective and doctrinal prose: Guicciardini's *Ricordi*, Caterina, Passavanti, the *Convivio*, the *Galateo*, Alberti, Castiglione. *Interpretation (tentative):* reflective and doctrinal discourse.
  - Period explains under 5% of any of the first three semantic axes.
- **Period is not the main structure.** Clustering the works does not recover the medieval/Renaissance split in either model: ARI 0.03 for A and 0.01 for B, at the permutation null. Clusters follow form (A: ARI 0.66) and genre (A 0.23, B 0.26). **Conventional periodisation is not the primary dimension of variation in these representations**; form and genre are. Because the corpus has only two periods so far, this is a first observation.
- **Robustness:**
  - Removing any of seven multi-work authors (Dante, Petrarca, Boccaccio, Machiavelli, Ariosto, Tasso, Bembo) leaves the rest almost unchanged: Procrustes ≤ 0.005, 5-NN overlap ≥ 0.965.
  - UMAP work-level neighbourhoods are stable across seeds (0.85).
  - Normalised and original text give nearly the same maps: style 0.001 / 0.90; meaning 0.008 / 0.81.
  - The length artefact in the raw embeddings recurs: raw PC2 correlates ρ 0.55 with segment length. The correction removes it, as in Phase 2.

### 3.3 Expected relationships and relationships across periods

These are neighbour ranks among 79 works (1 = nearest); "style / meaning / bag of words" refers to model A, model B and the LSA baseline. The pairs were fixed before any Renaissance result was computed.

| Pair | Style | Meaning | Bag of words |
|---|---:|---:|---:|
| Boiardo → Ariosto | 1 | 2 | 1 |
| Ariosto → Tasso, *Liberata* | 2 | 1 | 3 |
| Machiavelli, *Principe* → *Discorsi* | 1 | 1 | 1 |
| Machiavelli, *Istorie* → Guicciardini, *Storia* | 11 | **1** | 2 |
| Bruno, *Cena* → *Spaccio* | 1 | 2 | 1 |
| Straparola → Bandello | 14 | **2** | 3 |
| **Bandello → Boccaccio, *Decameron*** | **1** | **1** | **1** |
| **Bembo, *Rime* → Petrarca, *RVF*** | 2 | 2 | 1 |
| Masuccio → *Decameron* | 5 | 2 | 3 |
| Guicciardini → Villani | 23 | **3** | 6 |
| Tornabuoni → Jacopone | 12 | **3** | 4 |
| Mandragola → Calandria | 13 | 21 | 30 |
| Stampa → Colonna | 12 | 22 | 8 |

- The cross-period expectations of literary history are recovered computationally:
  - Bandello's novellas next to the *Decameron* in all three representations;
  - Bembo's Petrarchism next to Petrarca;
  - Renaissance historiography next to Trecento chronicles by meaning (not by style);
  - Tornabuoni's laude next to Jacopone's by meaning.
- In the frozen medieval model, the projected Renaissance works find the same nearest medieval work as in the global model in 81–88% of cases. Examples:
  - Bembo and Stampa → *RVF*;
  - Guicciardini → Villani, then Compagni and the *Anonimo romano*;
  - Cellini → Sacchetti and the *Decameron*;
  - Ariosto → *Teseida*;
  - Tasso's *Rime* → *RVF*.
- Two expectations are *not* met: the two erudite comedies (*Mandragola* and *Calandria*), and the two women Petrarchists (Stampa and Colonna).
  - The *Mandragola*'s nearest works are novella collections (Decameron, Straparola, Bandello) by meaning, and Ariosto's *Lena* by style. *Interpretation (tentative):* comedy plots read as novella material in these representations.
  - Stampa's nearest is Bembo in both models. The Stampa–Colonna relation is asymmetric: by meaning, Stampa is Colonna's third neighbour, while Colonna is only Stampa's 22nd. By style, Colonna's nearest works are Poliziano's *Stanze* and Alamanni.

### 3.4 The Renaissance period model (renaissance-v2, 47 works)

- Style PC1 is verse versus prose (verse −0.81).
- In the verse-only model, PC1 correlates +0.54 with date, separating earlier from later Renaissance verse.
- No human interpretation is attached to this set yet; the atlas shows its computed correlations.

## 4. Limitations

- **Edition effects grow with the time span.** Editions range from the 1499 Aldine *Hypnerotomachia* and the 1583 *Aminta* (near-diplomatic; normalisation changes about 11% of their tokens) to Laterza and Einaudi editions of the 20th century. One global style axis is entangled with edition year (§3.2). Period comparisons in the style model must keep this in mind.
- **Spelling-sensitive texts:**
  - The *Hypnerotomachia*'s nearest works by meaning are love lyric (Bembo, Stampa, *RVF*). This may be thematic, since it is a love allegory, or may come from its Latinate spelling. Flagged, not resolved.
  - The northern-dialect caveat from Phase 2 (Bonvesin, Giacomino) still applies.
- **Source monoculture.** Only Wikisource has been used. The Renaissance gaps (Ruzante, Burchiello, four women poets, Moderata Fonte) need other sources, whose terms must be checked first.
- **Rights of modern editions.** Several transcriptions follow 20th-century critical editions (the latest, Dionisotti's Bembo, 2001). All are older than the 20-year term of art. 85-quater. The atlas keeps showing excerpts only until a qualified check.
- **Probe lexicons** were written for medieval texts and have not been re-checked for Renaissance vocabulary.
- **Web data** has grown to 37 MB, which needs compression (gzip) or lazy loading before public deployment.

## 5. Next steps

1. **Renaissance gaps:**
   - check Liber Liber, Biblioteca Italiana and Internet Archive terms;
   - then acquire Ruzante, Burchiello, Tullia d'Aragona, Matraini, Battiferri and Fonte where the terms allow;
   - Vasari's *Vite* as sub-batch 1b.
2. **Batch 2 (Baroque, Arcadia, Enlightenment):** planning entries exist. Research the Wikisource holdings (Marino, Tassoni, Galileo, Goldoni, Parini, Alfieri, Beccaria, Vico…). Write normalisation rules v2 for 17th–18th-century prints, compare them with v1 on the new texts, and keep v1 for older periods.
3. **Freeze the global model:** once batch 2 is in, freeze `global-v2` (archive its inputs, as for medieval-v1) and project batch 2 into it, so the Renaissance results stay comparable.
4. **Edition confound:** test it directly by comparing works available in two editions on Wikisource (e.g. *Orlando furioso* 1532 vs 1928, Ariosto's *Satire* 1809 vs 1857).
5. **Before deployment:** compress the web data (gzip), and vendor Plotly with its licence.
