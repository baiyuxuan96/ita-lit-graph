# Phase 4, batch 2: Baroque, Arcadia and Enlightenment (c. 1600–1790)

Date: 2026-12-02. Catalogue: `corpus/batches/baroque-enlightenment.yaml`. Event log: `corpus/acquisition_log.jsonl`.
Computed results: `reports/validation.json`, `reports/comparability.json`, `reports/axes.json`, `reports/VALIDATION.md`,
`reports/qa_baroque-enlightenment.md`, `docs/COVERAGE.md`.

In this report, **computed** marks numbers produced by the pipeline. **Interpretation** marks readings of those numbers, which are always tentative.

## 1. Model versions before the batch

Before anything was refitted, the batch-1 models were frozen:

- **global-v2, medieval-v2 and renaissance-v2 are archived in `data/archive/global-v2/`.** The archive holds features, segments, passages, units, reports and the e5 embedding rows. The three sets are now `frozen: true` and share that archive.
- **The tests reproduce the frozen fits from the archive.** Each frozen set's coordinates are reproduced exactly (`tests/test_phase4.py`).
- **There are two new live sets.**
  - global-v3: every period, the default view.
  - baroque-enlightenment-v3: the batch's 44 works only.
- **There is one projection per frozen set.**
  - `later-into-medieval-v1` places Renaissance, Baroque and Enlightenment works on the Phase 2 medieval axes. It was formerly `renaissance-into-medieval-v1`, and its Renaissance coordinates were re-computed identically (maximum difference 0).
  - `later-into-global-v2` places the batch-2 works on the batch-1 global axes.
  - The base check before every projection reproduces the frozen coordinates exactly (error 0).

## 2. Research and acquisition

**Research.**
- I checked the it.wikisource `Autore:` pages of about 75 authors, the main titles, and the subpage structure of each candidate.
- Each candidate's proofreading level was recorded: 25% is transcribed only, 75% is proofread, 100% is validated.

**Acquired: 44 works, 2,543,894 words** (Baroque: 17 works, 1,448,954 words; Arcadia and Enlightenment: 27 works, 1,094,940 words).

| Area | Works |
|---|---|
| Narrative and mock-heroic verse | Marino *Adone*, Tassoni *Secchia rapita*, Lippi *Malmantile*, Meli *Don Chisciotti e Sanciu Panza* (Sicilian) |
| Lyric | Isabella Andreini *Rime*; Marinist lyric (Achillini, Ciro di Pers, Lubrano); Arcadian lyric (Filicaja, Guidi, Maggi); Faustina Maratti; Petronilla Paolini Massimi; Frugoni *Versi sciolti*; Parini *Odi* |
| Satire | Parini *Il giorno* (the 1763/1765 printed parts plus the posthumous Vespro and Notte) |
| Theatre | Maffei *Merope*; Metastasio *Didone*, *Olimpiade*; Goldoni *Locandiera*, *Rusteghi* (Venetian), *Baruffe chiozzotte* (Chioggia); Carlo Gozzi *Turandot*; Alfieri *Saul*, *Mirra* |
| Narrative and letters | Basile *Lo cunto de li cunti* (Neapolitan); Andreini *Lettere*; Gasparo Gozzi *Novellette e racconti* |
| Science | Galileo *Saggiatore*, *Dialogo*; Redi *Esperienze*; Algarotti *Newtonianismo per le dame* |
| Philosophy, politics, law, economics | Campanella *Città del sole*; Vico *Scienza nuova* (1744); Muratori *Difetti della giurisprudenza*; Galiani *Della moneta*; Beccaria *Dei delitti e delle pene*; Pietro Verri *Osservazioni sulla tortura*, *Discorso sull'indole del piacere e del dolore* |
| Polemic, moral and religious prose | Tarabotti *Inferno monacale*; Marinella *La nobiltà et l'eccellenza delle donne*; Bartoli *Dell'uomo di lettere*; Boccalini *Ragguagli di Parnaso* |
| History, travel, autobiography | Sarpi *Istoria del Concilio tridentino*; Muratori *Cristianesimo felice*; Magalotti *Relazione della China*; Carlo Gozzi *Memorie inutili*; Alfieri *Vita* |

**Diversity.**
- Women authors in the atlas rose from 6 to 11: Andreini (two works), Tarabotti, Marinella, Maratti and Paolini Massimi.
- Four works are in dialect (flag `dialect`): Neapolitan, Venetian, Chioggia Venetian and Sicilian.

**Partial at source** (flag `partial`):
- Marinella: only Part I, chapters I–V, is transcribed.
- Boccalini: part of the Laterza edition.
- Muratori's *Cristianesimo felice*: many chapters of volume II are untranscribed.

**Catalogued without text (13).** Each has its reason in the catalogue:
- not available on it.wikisource:
  - the periodical *Il Caffè*;
  - Gasparo Gozzi's *Osservatore*, partly covered by the *Novellette*;
  - Tesauro, Chiabrera's *Rime*, Segneri;
  - Salvator Rosa, Della Valle, Cortese (Neapolitan), Sarrocchi, Giannone;
- too little text: Pallavicino (front matter only), Baretti's *Frusta* (two articles), Bergalli (three sonnets).

**Moved to batch 3:** Alessandro Verri's *Notti romane* (1792–1804), because of its date.

## 3. Data quality: problems found and fixed

| Problem | Fix |
|---|---|
| Untranscribed scan pages are rendered by Wikisource as bare page titles ("Pagina:…djvu/83"), which the extractor took as text. Affected Muratori (18 chapters were nothing else), Marinella, Alfieri's *Vita* and, from batch 1, **Bruno's *Spaccio*** (18 pages in Parte terza, about 120 junk tokens). | Extraction now strips them and logs `untranscribed_pages` per section; QA flags them. Bruno was re-extracted and the event logged. The frozen sets keep the archived text and embeddings, so their results are unchanged. |
| The 1602 manuscript transcription of the *Città del sole* is diplomatic, with unexpanded abbreviations ("gr̃ia", "q̃sta"). The 1863 edition is a retranslation from the Latin. | Switched to the 1995 edition (Italian text, regular spelling; its 20-year edition right expired in 2015). |
| Paratext: editor's additions to Basile, a table of contents and verses by others in Marinella, a portrait page and Latin poems by others in Andreini's *Lettere*, an imprimatur in Muratori, author's prose summaries and intermezzi in Metastasio, prefaces and historical notes in Goldoni, a Latin document and drafts in Galileo, later rewritings in Parini. | Excluded in the recipes, with the reason given in a comment. |
| Editorial accents in the **stylistic** features. The 150 most frequent words included both forms of *più/piú*, *sì/sí*, *né/nè* and *perché/perchè*: Laterza editions use acutes, others graves. | Feature version 2: word-final accents are read as one form for the style features (`features.fold_final_accents`). After the change the word list has no accent pairs. Frozen sets keep version 1, and projections into them use version 1 (test added). |

**Accepted flags:**
- 22 short madrigals by Andreini (genuinely short);
- one short scene in *Saul*;
- Muratori's "Introduzione", which is the author's own opening.

## 4. Results (computed)

### Corpus and fit
- 124 works, 8,800,928 words, 23,795 segments, 18,264 passages.
- Explained variance of the first three axes:
  - global-v3 A: 19.6 / 11.8 / 6.6%;
  - global-v3 B: 5.5 / 3.2 / 2.5%;
  - baroque-enlightenment-v3 A: 21.2 / 13.6 / 6.2%.

### What adding the batch changed
global-v2 compared with global-v3 on the 80 works they share:

| Model | Procrustes | Mantel ρ | 5-NN Jaccard |
|---|---:|---:|---:|
| A | 0.009 | 0.994 | 0.86 |
| B | 0.118 | 0.999 | 0.93 |

- The distances between earlier works are almost unchanged.
- A-verse moves most (Procrustes 0.26), as new verse forms enter: Metastasio, Alfieri, Frugoni's blank verse.

### Projection agreement
Each projected work's nearest work of the frozen set, read on the frozen axes, compared with its nearest such work in global-v3:

| Projection | Model | Same nearest work |
|---|---|---:|
| into global-v2 | A | 86% |
| into global-v2 | B | 91% |
| into global-v2 | A-prose | 96% |
| into medieval-v1 (91 later works) | A | 74% |
| into medieval-v1 (91 later works) | B | 77% |

Agreement falls as the distance in time grows.

### Period structure
- Style axis 3 now has period η² 0.36 (0.28 in global-v2), date ρ +0.50 and edition year ρ −0.34.
- The other axes have η² < 0.10.
- Clustering recovers form well (ARI 0.50) and period weakly (A: ARI 0.055, null 95th percentile 0.025; B: 0.014).

### Stability
- **Removing one author at a time changes little.** Goldoni has the largest effect (5-NN Jaccard 0.94 in A); every other author is ≥ 0.965.
- **UMAP is less stable than in batch 1.** Agreement of work-level neighbourhoods across seeds fell from 0.85 to 0.65. Trustworthiness stays at 0.87, against 0.78 for 3D PCA.

### Pre-registered pairs
22 pairs were fixed in `validate.py` before any batch-2 result was computed. Each figure is the rank of the second work among the first work's 123 neighbours, in three models.

- **Recovered at rank ≤ 3 in all or most models:**
  - Goldoni's *Rusteghi* ↔ *Baruffe* (1/1/1);
  - Marino *Adone* → Marinist lyric (1/3/1);
  - Galileo *Saggiatore* → *Dialogo* (3/1/1);
  - *Didone* → *Olimpiade* (2/2/1);
  - Sarpi → Guicciardini (1/1/4);
  - *Adone* → *Liberata* (3/1/2);
  - Beccaria → Verri *Tortura* (4/1/1).
- **Recovered in one model only:**
  - Redi → Galileo in style (2), not meaning (33);
  - Gozzi's *Memorie* → Alfieri's *Vita* in meaning (1), not style (8);
  - Alfieri's *Vita* → Cellini in meaning (2);
  - Andreini's *Rime* → Tasso's *Rime* in meaning (1);
  - Basile → Straparola in meaning (2);
  - *Saul* → *Mirra* in style and bag-of-words (1/24/1).
- **Not recovered:**
  - Maffei's *Merope* → Alfieri's *Saul* (22/80/16);
  - Lippi's *Malmantile* → Pulci's *Morgante* (8/23/8).
- Overall, 20 of the 22 pairs fall within the 5 nearest works in at least one of the three models. That criterion is lenient; the full ranks are in `reports/VALIDATION.md`.

### Axes (computed statistics; interpretation in `config/axis_interpretations.yaml`)
- **A PC1:** verse ↔ prose (verse share −0.83); unchanged.
- **A PC2:** new. Comedies, including Goldoni's three plays and the Renaissance comedies, sit opposite Petrarchan lyric; verse share −0.43. It depends on question and exclamation rates, which come from editorial punctuation.
- **A PC3:** date and edition entangled; no interpretation.
- **B PC1:** verse and love lyric ↔ history and politics.
- **B PC2:** philosophical lexicon ρ +0.77.

## 5. Interpretation (tentative)

- **Genre and form still organise the maps more than period.** The new style axis 2 says that dramatic dialogue is now a major source of variation. Because it rests on punctuation, it partly measures how modern editors punctuate dialogue.
- **The semantic model places dialect texts by their language, not their content.**
  - Basile's nearest works by meaning are Rustico Filippi, Straparola, Aretino and the *Fiore*.
  - Goldoni's Venetian plays are nearest each other, then Basile.
  - The negative end of B PC2 holds the dialect works.

  This fits the warning already given for Bonvesin and Giacomino: a modern multilingual encoder reads non-standard spelling as a signal. Semantic neighbours of dialect works should not be read as thematic.
- **In meaning, Alfieri's tragedies sit with lyric verse rather than theatre.** *Saul*'s nearest works by meaning are Andreini's and the Arcadians' lyrics. In style they sit with the other tragedies and with Metastasio. Both readings are plausible, since Alfieri's dialogue is highly lyrical, but they also show that B tracks verse versus prose.
- **The edition and date confound on style axis 3 grew with the time span, as predicted.** The accent folding removed one editorial signal from the word list. Punctuation remains, and it cannot be separated from the author's practice in these editions.

## 6. Limitations and open items

- **Sources.** Only it.wikisource is used. The 13 gaps above need other sources whose terms must be checked first. Segneri's absence leaves Baroque preaching unrepresented.
- **Proofreading.** Six works rest on unproofread (25%) transcriptions; they carry the flag `unproofread`.
- **UMAP stability fell** (0.65 work-level). Read the C view with more caution than in batch 1.
- **Web data size.** The data is now 61 MB because six model sets are exported. Compression or lazy loading is needed before public deployment.
- **No test on spelling or dialect for embeddings.** No embedding model trained on historical or dialect Italian has been evaluated (`PHASE4_STRATEGY.md` §6).
