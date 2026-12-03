# Phase 2 report — corpus and analytical pipeline

Date: 2026-12-01 · Status: Phase 2 complete; ready for Phase 3 (MVP interface).

Every number below comes from [`reports/VALIDATION.md`](../reports/VALIDATION.md), which is generated from `reports/validation.json` by `python -m atlante.report`. This document adds the interpretation and states where it is tentative. How to run the pipeline is in [`PIPELINE.md`](PIPELINE.md). The per-work corpus table is in [`CORPUS_TABLE.md`](CORPUS_TABLE.md).

---

## 1. What was built

| Component | Result |
|---|---|
| Corpus | **33 works**, 1,934,403 words, 4,205 sections, from it.wikisource (transcriptions CC BY-SA 3.0 / GFDL). 2 of the 35 core works could not be acquired. |
| Provenance | Raw API responses cached with URL, time and SHA-256. The declared source edition of every work is in `corpus/editions.json` (from Wikisource's scan index or its *Infotesto*). |
| Texts | Original text as a tree of units (`data/texts/<work>/original.json`), plus a normalised copy with a per-unit log of the spelling rules applied. |
| Units | 4,205 sections (canto, poem, novella, chapter); 6,237 **segments** (≤ ~600 words, never crossing a section; used for embeddings); 4,031 **passages** (≥ 300 words, pooling consecutive short sections; used for stylometry). |
| Features | 455 tier-M features after correlation pruning: 5 lexical, 5 punctuation/structure, 4 rhetorical, 150 most-frequent-word, 300 character-3-gram. Also 6 verse features, used only in the verse-only model, and 6 tier-I probe lexicons that never place points. |
| Embeddings | 3 multilingual encoders compared (multilingual-e5-large, BGE-M3, multilingual MPNet), plus a TF-IDF/LSA baseline; both text versions. |
| Models | **A** stylistic PCA (plus within-form A-verse and A-prose); **B** semantic PCA; **C** semantic UMAP 3D. All fitted with each work weighted equally. |
| Validation | 13 checks, listed in §4. |
| Tests | `pytest`: 8 unit tests (tokeniser, normalisation, syllable counter, extraction, weighted PCA, length correction). |

## 2. Corpus: what changed from the proposal

- **Not acquired** (not on it.wikisource): Ristoro d'Arezzo, *Composizione del mondo*; Cecco d'Ascoli, *Acerba*. As a result, the corpus has no scientific prose and no encyclopaedic poem.
- **Partial texts** (the Wikisource transcription is incomplete; flagged in `CORPUS_TABLE.md`):
  - *Vita nuova*: chapters I–XIII only, 4.7k words.
  - Passavanti: Distinzione prima missing.
  - *Anonimo romano*: some chapters contain only the rubric.
- **Substitution:** for Caterina da Siena the available complete text is the *Libro della divina dottrina* (*Dialogo*, Fiorilli 1912), not the letters.
- **Assembled collections:** Guinizzelli, Cino, Rustico and the Sicilian anthology are built from the poems linked on Wikisource author pages. Their editions are mixed and, for Cino and Rustico, mostly undeclared. Cino's set probably includes poems of disputed attribution.
- **Editorial material removed** and logged per unit:
  - the rubrics printed before each canto of the *Commedia*;
  - the prose dedication and argument of the *Teseida*;
  - the prose proem of the *Filostrato*;
  - the editor's glosses on the *Fiammetta*;
  - Guittone's source notes;
  - Caterina's manuscript note.

  Verse works are analysed as verse only.
- **Editions:** these range from Moutier 1831 (*Filostrato*, *Teseida*) to Petrocchi 1994 (*Commedia*). Several are modern critical editions (Contini 1960 and 1964, Petrocchi, Porta 1979 and 1991, Favati 1970, Segre). Under the 20-year rule for critical editions (art. 85-quater L. 633/1941, as I understand it) none is still within that term today. Wikisource itself hosts them under CC BY-SA. **Before public deployment this should still be checked by someone qualified**, and the plan is to show excerpts plus links rather than full texts.
- **Balance:** Dante, Petrarca and Boccaccio make up 30% of works and 35% of words. Villani alone is 23% of words, but each work is weighted equally when the axes are fitted.

## 3. Methodological decisions taken during Phase 2

1. **Segments versus passages.** Short lyric poems (sonnets of about 100 words) are too short for stable stylometric rates. Stylometry therefore uses pooled passages of at least 300 words. In Model A, sections only get stylistic coordinates when they are at least 300 words long themselves (1,639 sections). Embeddings work on individual poems, so in Models B and C every section has a position.
2. **MATTR window of 100**, not the 500 in the proposal, because passages are 300–600 words.
3. **Embedding model: multilingual-e5-large on normalised text.**
   - All three encoders are robust to the normalisation: cosine between original and normalised ≥ 0.975, and top-1 retrieval of a segment's normalised version = 1.0.
   - e5 had the highest within-work coherence (0.70) and the highest agreement with the bag-of-words baseline (ρ = 0.76).
   - **Caveat:** substantive normalisation (≥ 3% of tokens changed) affected only 510 segments in 4 works (Petrarca's *et*, Jacopone's u/v, Bonvesin's and Giacomino's k). Most editions are already normalised by their editors, so this test is weaker than it looks.
4. **Length correction of embeddings: a change prompted by validation.** Raw e5 embeddings carry a strong segment-length signal. The second semantic component correlated ρ = 0.76 with log segment length, separating 100-word sonnets from 400-word prose windows. That is not a semantic property, so B and C now use embeddings with log length regressed out (`analysis.length_residualise`; `length_adjust: true` in the config).
   - After the correction, the correlation is −0.07.
   - The work-level neighbour lists change substantially (5-NN Jaccard 0.57 between raw and adjusted).
   - The raw variant is kept in the validation report for comparison.
5. **Neighbours are computed in the full space.** Three components carry 37% of the variance in A but only 13% in B. The 3D view of B is therefore a very lossy summary. UMAP (C) preserves local neighbourhoods better than PCA in 3D (trustworthiness 0.87 against 0.78).

## 4. Findings (computed), with interpretation (tentative where marked)

### Model A — stylistic PCA

- **PC1 (21.7%) is verse versus prose.**
  - Form explains 71% of passage-level PC1 variance (η²).
  - At work level PC1 correlates −0.84 with verse share.
  - It loads on word length, the share of long and short words, elision and local repetition.
  - It also correlates with the love lexicon (−0.64) and with narrative and political vocabulary. These are almost certainly by-products of form: lyric is verse and chronicles are prose.
  - The loadings are very stable: bootstrap congruence 0.98.
  - This is the outcome predicted in the proposal. The verse-only and prose-only models (A-verse, A-prose) are where stylistic variation *within* a form can be explored.
- **PC2 and PC3 (8.4% and 7.4%)** load on punctuation-derived features: sentence length, question and exclamation rates, comma rate. **No literary interpretation is offered.**
  - No covariate except a weak date correlation on PC2 (ρ = −0.35, CI just excluding 0) reaches |ρ| ≥ 0.35.
  - Punctuation is the modern editor's. Removing the punctuation features moves the 3D map more than anything else (Procrustes 0.20).
- **The 450 frequency features hardly shape the 3D view** (removing them changes it by 0.006). They do shape the neighbour lists (5-NN Jaccard 0.75). In practice, the few lexical, structural and rhetorical measures set the axes, and the function-word and n-gram profiles refine who is near whom.
- **Original versus normalised text:** the map is practically unchanged (0.002; 5-NN 0.92).
- **Edition year:** no significant correlation with any of the first three axes. With about 30 works this test has little power.

### Model B — semantic PCA (length-adjusted)

- **PC1 (6.9%)** runs from lyric and love to narrative, chronicle and mercantile text:
  - love lexicon +0.75;
  - political −0.63;
  - mercantile −0.63;
  - verbs of speech −0.54;
  - verse share +0.60.

  *Interpretation (tentative):* a thematic axis from amorous lyric to the narration of events. It is partly entangled with form, because the lyric works are the verse works.
- **PC2 (3.3%)** correlates with the religious (+0.55) and philosophical (+0.54) lexicons. Its positive end holds the *Fioretti*, Caterina, Passavanti, Giamboni and the *Convivio*. *Interpretation (tentative):* a devotional and doctrinal axis.
- **PC3 (2.8%)** correlates with date (+0.55) and verbs of speech (+0.54). Its loadings are the least stable (bootstrap congruence 5th percentile 0.43). **No interpretation is offered.**
- **Northern texts:** Bonvesin and Giacomino form their own group in *both* A and B. In A this is expected (alexandrines, Lombard and Veronese orthography). In B it may mean that e5 responds to dialect spelling rather than content. **This needs checking before reading B for northern texts.**

### Comparisons

- **Style versus meaning:** the A and B work-distance matrices are related (Mantel ρ = 0.52) but share only 30% of 5-nearest neighbours. They measure different things, as intended.
- **Conventional groupings:**
  - A recovers **form** (ARI 0.82; permutation null 95th percentile 0.09).
  - B recovers conventional **genre** better than A (ARI 0.48 against 0.26; null ≈ 0.1).
  - Neither recovers fine **traditions** (ARI 0.14–0.24): Sicilian, Siculo-Tuscan, Stilnovo and comic-realistic.
  - In B, all lyric collections, the *Commedia*, the *Triumphi* and the *Fiammetta* fall in one cluster.
- **Leave-one-author-out:** removing Dante, Petrarca or Boccaccio hardly moves the other works (Procrustes ≤ 0.05; 5-NN Jaccard ≥ 0.93). Equal weighting per work works as intended.
- **Expected relationships:**

  | Expected pair | A (style) | B (meaning) | Note |
  |---|---|---|---|
  | *Novellino* → Sacchetti | 1st | 1st | |
  | *Decameron* → Sacchetti | 2nd | 1st | |
  | *Filostrato* → *Teseida* | 1st | 2nd | |
  | Lentini → Sicilian anthology | 1st | 1st | |
  | Cavalcanti → Dante's *Rime* | 1st | 1st | |
  | Villani → Compagni | 6th | 1st | similar subject, different style |
  | Passavanti → *Fioretti* | 1st | 19th | similar style, different subject |

  The last two rows show the A/B difference working in both directions.
- ***Il Fiore*:** it is not specially close to Dante in either model (*Commedia* 7th and 8th, Dante's *Rime* 5th and 6th). Its nearest semantic neighbours are the *Decameron*, Rustico, Angiolieri and Sacchetti. This is a statement about distances in these representations only. **The atlas takes no position on attribution.**
- **UMAP (C):** 5-NN overlap of work positions across seeds is 0.80; segment-level 10-NN overlap across seeds is only 0.53. Fine-grained UMAP neighbourhoods should not be over-read.

## 5. Known limitations

- **"Original" text** is the edition's text, which in most cases is already editorially regularised. Only four works are close to diplomatic.
- **No tier-A features (POS tags, parsing) yet.** No tagger has been evaluated on Old Italian. The next step would be gold data from DanteSearch or OVI, as proposed in Phase 1.
- **The syllable counter** is an orthographic approximation. It gives 11 for standard hendecasyllables in the tests and averages 10.6–10.8 on the *Commedia*, the *Fiore* and the RVF. It miscounts some hiatus and diaeresis cases.
- **Probe lexicons** are hand-made and interpretive (tier I). They are used only to *describe* axes.
- **Semantic embeddings** come from a modern multilingual model. The length artefact was found and corrected. Other artefacts, such as a possible dialect effect for northern texts, may remain.
- **The corpus has 33 works**, so work-level correlations have wide confidence intervals; they are reported with every correlation.

## 6. Recommendations for Phase 3

- **Default views:**
  - Model A in *exploratory mode*, with PC1 labelled "PC1 (21.7%) — correlates with verse/prose (ρ = −0.84)".
  - Model B with the tentative labels above.
  - Model C with its standing warning about axes and distances.
- **Model A for verse and prose:** offer the A-verse and A-prose maps as first-class views; otherwise Model A mostly shows form.
- **Section-level points** should come from B and C. In A only long sections have coordinates.
- **Next step:** an `export` stage writing compact JSON (works, sections, coordinates per model, full-space neighbours, loadings, probe values, provenance) for the static front end.
