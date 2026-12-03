# Phase 4, batch 4: Late Romanticism, Realism, Verismo, Decadentism and Symbolism (c. 1861–1915)

Dates: 2026-12-02 to 2026-12-03. Catalogue: `corpus/batches/realism-decadentism.yaml`. Event log: `corpus/acquisition_log.jsonl`.

Computed results:
- `reports/validation.json`, `reports/comparability.json` and `reports/axes.json`;
- `reports/VALIDATION.md` and `reports/qa_realism-decadentism.md`;
- `docs/COVERAGE.md`.

In this report, **computed** marks numbers produced by the pipeline. **Interpretation** marks readings of those numbers, which are always tentative.

## 1. Model versions before the batch

**Frozen.** The batch-3 models were frozen before refitting: global-v4 and romanticism-v4 share the archive `data/archive/global-v4/` (inputs and all 36,352 e5 embeddings). The tests reproduce both from it.

**New live sets:**
- global-v5: every period, the default view;
- realism-decadentism-v5: batch 4 only (periods `realism` and `decadentism`).

**Projections.** There is one per frozen global set, and every base check reproduces the frozen coordinates exactly (error 0):

| Projection | Works projected |
|---|---:|
| `later-into-medieval-v1` | 182 |
| `later-into-global-v2` | 135 |
| `later-into-global-v3` | 91 |
| `later-into-global-v4` (new) | 52 |

## 2. Research and acquisition

- **Research.** I checked the `Autore:` pages of 85 authors. For every candidate I recorded its subpage structure, proofreading level and the "Anno di pubblicazione" in its Wikisource header.
- **Pre-registration.** The 25 neighbour pairs below and three more leave-one-author-out authors (Verga, D'Annunzio, Pascoli) were fixed in `atlante/validate.py` before any batch-4 text was acquired.
- **Acquired: 52 works, 2,735,992 words, 7,009 segments.** Every page was found (0 missing).

| Area | Works |
|---|---|
| Carducci, Pascoli, D'Annunzio (verse) | *Odi barbare*, *Rime nuove*; *Myricae*, *Canti di Castelvecchio*; *Alcyone*, *Poema paradisiaco* |
| Other verse | Negri *Fatalità*; Campana *Canti orfici*; Arrigo Boito *Il libro dei versi*; Praga *Penombre*; Stecchetti *Postuma*; Rapisardi *Lucifero*; Graf *Le Danaidi*; Contessa Lara *Versi*; Aganoor *Leggenda eterna* |
| Dialect verse | Pascarella *Sonetti* (with *Villa Gloria*) and *La scoperta de l'America* (romanesco) |
| Verismo | Verga *Storia di una capinera*, *Vita dei campi*, *I Malavoglia*, *Novelle rusticane*, *Cavalleria rusticana* (play), *Mastro-don Gesualdo*; Capuana *Giacinta*, *Il marchese di Roccaverdina*; De Roberto *I Viceré*; Serao *Fantasia*, *Il ventre di Napoli* |
| Scapigliatura and late Romantic prose | Tarchetti *Fosca*; Camillo Boito *Senso*; Dossi *L'Altrieri*; Imbriani *Dio ne scampi dagli Orsenigo*; De Amicis *Cuore*; Collodi *Pinocchio*; De Marchi *Il cappello del prete*; Neera *Teresa*; Marchesa Colombi *Un matrimonio in provincia*; Sperani *La fabbrica*; Salgari *Il Corsaro Nero* |
| Decadentism and the turn of the century | Fogazzaro *Malombra*, *Piccolo mondo antico*; D'Annunzio *Il piacere*, *La figlia di Iorio*; Giacosa *Una partita a scacchi*; Svevo *Una vita*, *Senilità*; Deledda *Elias Portolu*, *Canne al vento* |
| Memoir, criticism, essay | Settembrini *Ricordanze*; Abba *Da Quarto al Volturno*; Belgioioso *Della presente condizione delle donne*; De Sanctis *Storia della letteratura italiana* |

**Women authors in the atlas:** 23 (from 14). Serao, Negri, Deledda, Aganoor, Contessa Lara, Neera, Marchesa Colombi, Sperani and Belgioioso are new.

**Catalogued without text (5):**
- Serao's *Il paese di cuccagna*: not on it.wikisource;
- Zanella's *Versi*: only the dedication is transcribed;
- Lombroso's *L'uomo delinquente*: only the introduction and postface;
- Di Giacomo (Neapolitan) and Fucini (Pisan): their author pages list no texts.

**Left to batch 5:** Pirandello, whose novels date from 1901. Svevo's *Senilità* (1898) was moved here from the batch-5 plan by date.

**Editions.** Several texts come from later printings than the first edition, as their Wikisource headers state: *Rime nuove* (1906), *Canti di Castelvecchio* (1907), *Elias Portolu* (1920), *Una vita* (1938), *Senilità* (the revised 1927 edition), *Il cappello del prete* (1918) and Settembrini (1934). Each catalogue entry's date note says so.

## 3. Data quality: problems found and fixed

| Problem | Fix |
|---|---|
| **Verse plays lost all their text.** D'Annunzio's *La figlia di Iorio* and Giacosa's *Una partita a scacchi* type every verse line as `<dd>` under a speaker `<dt>`. The extractor read these as prose, and `verse_only` then dropped all of it (0 and 974 words). | New recipe flag `dl_verse` (`extract._dl_verse`; unit test): each `<dd>` is a verse line and the speaker a heading. Stage directions are still dropped by `verse_only`, as for Alfieri and Manzoni. Result: 2,898 and 746 verse lines. |
| Giacosa's dedication to Federigo Pastoris was crawled as text. | Excluded in the recipe. |
| **Wrong text at source.** On it.wikisource the page of Pascoli's "Il compagno dei taglialegna" shows the scan pages of "L'uccellino del freddo". | The repeat is dropped by the identical-section check, so that poem is missing; recorded in the catalogue. |
| Pages linked twice from the same index: 61 in *Castelvecchio* (flat and nested copies), 3–4 each in Carducci, *Alcyone* and Campana, 1 each in *Vita dei campi* and De Sanctis. | Dropped by the identical-section check and logged. |
| Senilità was catalogued in both the batch-4 and the batch-5 plan; segmentation refused the duplicate id. | Kept in batch 4 (printed 1898); the batch-5 plan records the move. |
| The Wikisource client did not retry when the server closed the connection (one failure during `editions`). | `RemoteDisconnected` and other connection errors are now retried like timeouts. |
| Five new genre labels (`drama`, `short stories`, `journalism`, `literary criticism`, `scientific prose`) had no colour group, so 8 works were missing from the genre legend. | `drama` → `theatre` and `short stories` → `narrative prose` (the novella stays in `tradition`), as in earlier batches; the atlas maps the other three. Validation was re-run afterwards. |
| Surnames with a capitalised particle were shortened wrongly in labels ("Roberto", "Amicis", "Sanctis", and "Ponte" for Da Ponte since batch 3). | `shortAuthor` keeps De, Da, Di, Del, Della, Lo with the surname. |

**Accepted flags:**
- the "Introduzione" of Verga's *Capinera* and of Dossi's *L'Altrieri*, which are the authors' own text;
- the dated letters at the end of the *Capinera* (short sections with digits);
- digits in Settembrini (statistics of the Santo Stefano prison, dates);
- seven short poems (Pascoli, Stecchetti, Graf, Aganoor).

**Prefaces.** As in every batch, prefaces and dedications are excluded by default, so Verga's preface to the *Malavoglia* and Pascoli's to *Myricae* are not in the corpus.

**Proofreading.** Three works rest on unproofread (25%) transcriptions: Stecchetti, Neera and Giacosa (flag `unproofread`). Eight more are at 75%.

## 4. Results (computed)

### Corpus and fit
- 215 works, 15,233,364 words, 43,361 segments, 32,423 passages.
- Explained variance of the first three axes:
  - global-v5 A: 18.5 / 10.9 / 7.4%;
  - global-v5 B: 5.3 / 3.8 / 3.0%;
  - realism-decadentism-v5 A: 19.1 / 10.1 / 7.1%; B: 5.9 / 3.8 / 2.8%.

### What adding the batch changed
On the works the versions share:

| Comparison | Model | Mantel ρ | 5-NN Jaccard |
|---|---|---:|---:|
| global-v4 vs global-v5 (163 works) | A | 0.997 | 0.90 |
| global-v4 vs global-v5 (163 works) | B | 0.999 | 0.91 |
| global-v3 vs global-v5 (124 works) | A | 0.994 | 0.89 |
| global-v2 vs global-v5 (80 works) | A | 0.986 | 0.82 |
| global-v2 vs global-v5 (80 works) | B | 0.997 | 0.83 |

The earlier works' structure is stable. The batch-4 works in their own period model against global-v5: A Mantel 0.985 (5-NN 0.80), B 0.95 (5-NN 0.65).

### Projection agreement
Each projected work's nearest frozen-set work, read on the frozen axes, compared with the same in global-v5. Batch-4 works only:

| Projection | A | B |
|---|---:|---:|
| into global-v4 | 88% | 96% |
| into global-v3 | 77% | 90% |
| into global-v2 | 69% | 96% |
| into medieval-v1 | 42% | 81% |

In style, agreement falls as the frozen set gets older; in meaning, it stays high.

### Period structure
- Style axis 3: period η² 0.36, date ρ +0.59, edition year ρ −0.23. This is slightly lower than in global-v4 (0.40).
- **Meaning axis 2 is new: period η² 0.43, date ρ +0.50.** The meaning axes of earlier global sets had η² < 0.06.
  - Genre explains 68% of it, so part of the effect is batch 4's high share of novels.
  - **Within narrative prose alone (48 works), it still correlates +0.82 with date** (η² period 0.73). Within verse (88 works) the correlation is +0.38.
- Clustering recovers form (A: ARI 0.40) and genre (A: 0.25; B: 0.12). Period recovery stays weak (A: 0.11, null 95th percentile 0.01; B: 0.002).

### Stability
- **Removing one author at a time changes little.** All authors have 5-NN Jaccard ≥ 0.98 except Goldoni (0.93 in A) and Verga (0.97 in A). D'Annunzio and Pascoli are 0.98–1.0.
- **UMAP:** work-level stability across seeds fell to 0.56 (0.66 in global-v4); trustworthiness is 0.88, against 0.78 for 3D PCA.

### Pre-registered pairs
25 pairs were fixed before acquisition. Each figure is the rank among 214 neighbours in three models: style / meaning / bag-of-words.

**Within the period** (17 pairs):

| Pair | Ranks | Result |
|---|---|---|
| *Vita dei campi* → *Novelle rusticane* | 1/1/1 | recovered |
| *Odi barbare* → *Rime nuove* | 1/1/1 | recovered |
| *Piccolo mondo antico* → *Malombra* | 1/1/1 | recovered |
| *Myricae* → *Castelvecchio* | 3/1/1 | recovered |
| *Una vita* → *Senilità* | 1/6/1 | recovered in style and bag-of-words |
| *Canne al vento* → *Elias Portolu* | 3/15/3 | recovered in style and bag-of-words |
| *Giacinta* → *Roccaverdina* | 1/6/11 | style |
| Arrigo Boito → Praga | 7/1/1 | recovered in meaning and bag-of-words |
| *Malavoglia* → *Mastro-don Gesualdo* | 55/3/4 | meaning and bag-of-words, not style |
| *Cavalleria* (play) → *Vita dei campi* | 48/3/3 | meaning and bag-of-words, not style |
| *Fosca* → *Senso* | 19/1/7 | meaning |
| *Viceré* → *Mastro-don Gesualdo* | 45/5/14 | meaning |
| *Alcyone* → *Poema paradisiaco* | 23/6/4 | bag-of-words; weaker |
| Settembrini → Abba | 41/7/4 | bag-of-words; weaker |
| Neera → Marchesa Colombi | 8/7/7 | weaker |
| *Il piacere* → *Fosca* | 19/7/12 | weaker |
| *Cuore* → *Pinocchio* | 12/73/8 | not recovered in meaning |

**Across periods** (8 pairs):

| Pair | Ranks | Result |
|---|---|---|
| Pascarella's *Sonetti* → Belli | 1/2/2 | recovered |
| *I Viceré* → Nievo's *Confessioni* | 9/1/10 | meaning |
| Settembrini → Pellico's *Prigioni* | 45/2/1 | meaning and bag-of-words |
| *Capinera* → *Ortis* | 20/7/3 | bag-of-words; weaker |
| *Malavoglia* → *Promessi sposi* | 14/6/11 | weaker |
| *Piccolo mondo antico* → *Promessi sposi* | 21/8/14 | weaker |
| *Myricae* → Leopardi's *Canti* | 16/27/19 | not recovered |
| *Rime nuove* → Foscolo's carmi | 31/20/23 | not recovered |

### Axes
Interpretations are in `config/axis_interpretations.yaml`.
- **A PC1:** verse ↔ prose (verse share −0.80).
- **A PC2:** lyric ↔ dramatic dialogue (Verga's *Cavalleria* joins Goldoni and the *Calandria*).
- **A PC3:** date and edition entangled; no interpretation.
- **B PC1:** verse and love lyric ↔ history and politics.
- **B PC2 (new):** political and doctrinal treatise ↔ novel of private life.
- **B PC3:** reflective and doctrinal prose (the former B PC2).

## 5. Interpretation (tentative)

- **Verga's two novels are far apart in style but close in meaning** (style rank 55, meaning 3). The same holds for *Cavalleria* and *Vita dei campi* (48/3). One plausible reading: Verga's style changes between the choral free indirect speech of the *Malavoglia* and the *Mastro-don*, and between prose fiction and a play, while his subject matter stays Sicilian and rural. These models cannot test that reading directly.
- **The meaning model now has an axis for the modern novel.** At one end are the realist and psychological novels of private life (Verga, Svevo, Neera, Marchesa Colombi, Serao, Capuana); at the other are Machiavelli, Vico, Beccaria and Gioberti. The correlation with date holds within narrative prose alone, so this is not only novels against treatises. It could reflect new subject matter (domestic and inner life, dialogue) or the multilingual encoder's response to modern Italian, which is closer to its training data. These models cannot separate the two. Cross-period meaning distances involving post-1860 prose should be read with this in mind.
- **Pascarella sits next to Belli** in all three models (ranks 1/2/2), as expected for the two romanesco sonnet writers. Since dialect works now keep their spelling, this is consistent with both shared language and shared genre.
- **Scapigliatura pairs mostly hold in meaning:** Boito → Praga and *Fosca* → *Senso* are rank 1 in meaning.
- ***Cuore* and *Pinocchio* are not close in meaning** (rank 73) although they are stylistically near (12). The pairing rested on their shared audience (children's books) rather than subject matter: a school diary and a fable.
- **Expectations of continuity in lyric are not supported:** *Myricae* → Leopardi's *Canti* and Carducci → Foscolo are not recovered in any model.

## 6. Limitations and open items

- **Gaps:** Serao's *Paese di cuccagna*, Zanella, Lombroso, Di Giacomo and Fucini have no usable text on it.wikisource. The batch has no Neapolitan or Tuscan dialect verse.
- **Missing poem:** Pascoli's "Il compagno dei taglialegna" (wrong text at source).
- **Unproofread transcriptions:** Stecchetti, Neera and Giacosa.
- **Later editions:** several texts come from later printings (section 2); Svevo's *Senilità* is the 1927 revision.
- **Meaning axis 2** follows date within prose; its meaning is undecided (section 5).
- **UMAP stability** fell to 0.56. The UMAP view should be read for local neighbourhoods only.
- **Web data:** 153 MB on disk across ten model versions. `sections.json` is now 11.8 MB and loaded at start; it should be split per set before public deployment.
