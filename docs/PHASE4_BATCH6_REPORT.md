# Phase 4, batch 6: interwar period and Second World War (c. 1920–1945)

Date: 2026-12-03. Catalogue: `corpus/batches/interwar.yaml`. Event log: `corpus/acquisition_log.jsonl`.

Computed results:
- `reports/validation.json`, `reports/comparability.json` and `reports/axes.json`;
- `reports/VALIDATION.md` and `reports/qa_interwar.md`;
- `docs/COVERAGE.md`.

In this report, **computed** marks numbers produced by the pipeline. **Interpretation** marks readings of those numbers, which are always tentative.

## 1. Model versions before the batch

**Frozen.** The batch-5 models were frozen before refitting: global-v6 and early-20th-v6 share the archive `data/archive/global-v6/` (inputs and all 46,128 e5 embeddings). The tests reproduce both from it.

**New live sets:**
- global-v7: every period, the default view;
- interwar-v7: batch 6 only (period `interwar`). It has no A-verse model, because the period has only 2 works with verse passages; the atlas falls back to the other models.

**Projections.** There is one per frozen global set, and every base check reproduces the frozen coordinates exactly (error 0):

| Projection | Works projected |
|---|---:|
| `later-into-medieval-v1` | 249 |
| `later-into-global-v2` | 202 |
| `later-into-global-v3` | 158 |
| `later-into-global-v4` | 119 |
| `later-into-global-v5` | 67 |
| `later-into-global-v6` (new) | 34 |

## 2. Research and acquisition

- **Research.** I checked the `Autore:` pages of 42 more authors, beside the 75 of batch 5, several of whom were still writing in the 1920s and 1930s. For each candidate I recorded the subpage structure, the proofreading level and the edition named in the Wikisource header.
- **Copyright.** What counts is the author's death date, not the publication date: works first printed in the 1930s and 1940s are free if their author died before 1956. Eleven planned works are excluded because their authors died later: Alvaro, Moravia, Montale, Quasimodo, Gatto, Silone, Gadda, Vittorini, Ginzburg, Pratolini, Fenoglio. Alvaro (died 1956) becomes free on 1 January 2027.
- **Pre-registration.** The 26 neighbour pairs below and one more leave-one-author-out author (Deledda) were fixed in `atlante/validate.py` before any batch-6 text was acquired.
- **Acquired: 34 works, 1,173,885 words, 2,769 segments, 2,601 passages.** Every page was found (0 missing).

| Area | Works |
|---|---|
| Pirandello | *Uno, nessuno e centomila*; *Sei personaggi in cerca d'autore* (1921 text), *Enrico IV*, *Vestire gli ignudi*, *Ciascuno a suo modo*, *Questa sera si recita a soggetto*, *I giganti della montagna* |
| Svevo | *La coscienza di Zeno*; *La novella del buon vecchio e della bella fanciulla ed altri scritti* |
| Novel and short prose | Tozzi *Il podere*, *Giovani*; Deledda *La fuga in Egitto*, *Annalena Bilsini*, *Cosima*; Negri *Stella mattutina*; Vivanti *Sorella di Messalina*; Guglielminetti *La porta della gioia*; Panzini *Io cerco moglie!*; Ojetti *Mio figlio ferroviere*; Marinetti *Scatole d'amore in conserva*; Pavese *Paesi tuoi*, *La spiaggia* |
| Verse | Pavese *Lavorare stanca* (the 104 poems of 1930–40 in Calvino's 1967 edition; flag `selection`) |
| Theatre, memoir, biography | Marinetti *Il tamburo di fuoco*; Petrolini *Un po' per celia e un po' per non morir...*; Savinio *Narrate, uomini, la vostra storia* |
| Essay and criticism | Marinetti and Fillìa *La cucina futurista*; Gobetti *La frusta teatrale*; Tilgher *Il Caso* |
| Political prose | Gentile *Manifesto degli intellettuali fascisti*; Mussolini and Gentile *La dottrina del fascismo*; Turati *Pace e disarmo contro il fascismo*; Rosselli *Scritti politici e autobiografici*; Gramsci *Quaderni del carcere*, Quaderno 1 (flag `selection`) |

The political texts of the regime and of its opponents are catalogued as political prose, as documents of the period. The catalogue header says that their inclusion implies no endorsement.

**Women authors:** 6 of the 34 works (Deledda ×3, Negri, Vivanti, Guglielminetti). The atlas now holds 39 works by women.

**Catalogued without text (10, beside the 11 copyright exclusions):**
- not on it.wikisource: Gramsci's *Lettere dal carcere*, Croce's *Manifesto degli intellettuali antifascisti*, Gobetti's *La rivoluzione liberale*, Rosselli's *Socialismo liberale*, Pozzi's *Parole* (the author page lists no texts), Drigo's *Maria Zef* (only her 1913 *La Fortuna* is there);
- excluded on quality: Matteotti's speech of 30 May 1924. The Wikisource text is the stenographic record, with the interruptions of other deputies interleaved, and is 50% proofread;
- post-war, left for a later batch (metadata only, period `postwar`): Pavese's *Il carcere*, *La casa in collina*, *La luna e i falò*.

**Editions.** Several texts come from later printings, as their Wikisource headers state, and each catalogue entry's date note says so:
- *Uno, nessuno e centomila*: Mondadori, 1936;
- *Vestire gli ignudi*, *Ciascuno a suo modo*, *Questa sera* and *I giganti*: *Maschere nude*, 1965;
- *La coscienza di Zeno*: 1930 edition;
- *Paesi tuoi* and *La spiaggia*: *Romanzi*, Einaudi 1961;
- *Lavorare stanca*: Calvino's 1967 edition;
- Savinio: 1944;
- Gramsci: the Einaudi critical edition.

For *Sei personaggi*, the 1921 Bemporad text was chosen over the 1925 revision.

## 3. Data quality: problems found and fixed

| Problem | Fix |
|---|---|
| ***La cucina futurista*'s preface escaped the preface rule.** Its heading is lower case ("prefazione"), and the corpus-wide exclusion is case-sensitive. | Recipe exclude `^prefazione$` added and the work re-acquired by id (6 sections, 35,139 words). The preface is not by Marinetti and Fillìa. |
| **Pages linked twice under variant titles.** The same page was linked under a straight and a typographic apostrophe, or with and without a space after the numeral: 6 in Guglielminetti, 2 in Tozzi's *Giovani*, 2 in Gobetti. | Dropped by the identical-section check (Guglielminetti 17 → 11 sections, *Giovani* 23 → 21, Gobetti 14 → 12). |

**Accepted flags and known features of the texts:**
- the "Avvertenza" of *Questa sera si recita a soggetto*, which is Pirandello's own instruction on how the play is announced, part of the play;
- in Gentile's manifesto, the 2 opening newspaper-framing blocks;
- in Gramsci's notebook, one leaked page header and the editorial § numbers (§1–158, complete).

**Excluded by rule:** the "Prefazione" of *La coscienza di Zeno*, signed by the fictional Dottor S. It belongs to the novel, but the corpus-wide preface rule excludes it, and the catalogue entry says so.

**Proofreading.** Two works rest on unproofread (25%) transcriptions: Ojetti's *Mio figlio ferroviere* and Gramsci's Quaderno 1 (flag `unproofread`).

## 4. Results (computed)

### Corpus and fit
- 282 works, 17,534,459 words, 48,897 segments, 37,551 passages.
- Explained variance of the first three axes:
  - global-v7 A: 18.2 / 11.6 / 7.2%;
  - global-v7 B: 4.8 / 4.7 / 2.9%;
  - interwar-v7 A: 21.5 / 9.9 / 6.9%; B: 10.3 / 4.0 / 3.2%.

### What adding the batch changed
On the works the versions share:

| Comparison | Model | Mantel ρ | 5-NN Jaccard |
|---|---|---:|---:|
| global-v6 vs global-v7 (248 works) | A | 0.999 | 0.92 |
| global-v6 vs global-v7 (248 works) | B | 1.000 | 0.97 |
| global-v5 vs global-v7 (215 works) | A | 0.997 | 0.89 |
| global-v5 vs global-v7 (215 works) | B | 0.999 | 0.95 |
| global-v4 vs global-v7 (163 works) | A | 0.992 | 0.87 |
| global-v4 vs global-v7 (163 works) | B | 0.997 | 0.88 |
| global-v2 vs global-v7 (80 works) | A | 0.979 | 0.78 |
| global-v2 vs global-v7 (80 works) | B | 0.994 | 0.78 |

Adding 34 works barely moves the earlier structure. The batch-6 works in their own period model against global-v7: A Mantel 0.968 (5-NN 0.87), B 0.998 (5-NN 0.93).

### Projection agreement
Each projected work's nearest frozen-set work, read on the frozen axes, compared with the same in global-v7. Batch-6 works only (34):

| Projection | A | B |
|---|---:|---:|
| into global-v6 | 97% | 94% |
| into global-v5 | 88% | 97% |
| into global-v4 | 74% | 97% |
| into global-v3 | 74% | 76% |
| into global-v2 | 79% | 53% |
| into medieval-v1 | 50% | 41% |

Agreement again falls as the frozen set gets older. **Unlike batches 4 and 5, meaning falls faster than style for the two oldest sets:** B agrees in 53% and 41% of cases (batch 5: 79% and 76%), A in 79% and 50%.

### Period structure
- Style axis 3: period η² 0.26, date ρ +0.44, edition year ρ −0.16 (global-v6: 0.31, +0.52, −0.17).
- **Meaning axis 2 (treatise ↔ novel of private life):** period η² 0.34, date ρ +0.51 (global-v6: 0.47, +0.59).
  - Within narrative prose (83 works) it correlates +0.62 with date (0.70 in global-v6 with 67 works).
  - **The interwar novels stay on the plateau.** Mean score of narrative prose by period: medieval −0.01, Renaissance −0.01, Neoclassicism-Romanticism 0.02, Realism 0.09, Decadentism 0.10, early 20th century 0.09, interwar 0.09.
  - Within batch 6, the highest are Pavese's *Paesi tuoi* and *La spiaggia* and Deledda's *La fuga in Egitto* (0.12–0.14); the lowest are Marinetti's *Scatole d'amore*, Ojetti and Panzini (0.04–0.06).
- Clustering recovers form (A: ARI 0.31) and genre (A: 0.20; B: 0.10), less than in global-v6 (0.42, 0.24, 0.14). Period recovery stays weak (A: 0.11, null 95th percentile 0.01; B: 0.003).

### Stability
- **Removing one author at a time changes little.** All authors have 5-NN Jaccard ≥ 0.985, except:
  - Goldoni: 0.96 in A;
  - Pirandello: 0.91 in A, 0.985 in B. He now has 13 works, 5% of the corpus.
  - Deledda, added this batch: 0.996 in A, 0.989 in B.
- **UMAP:** work-level stability across seeds is 0.69 (as in global-v6); trustworthiness is 0.87, against 0.76 for 3D PCA.
- **Bootstrap loading congruence:**
  - A: 0.99 / 0.99 / 0.99.
  - B: 0.88 / 0.87 / 0.92 (5th percentiles 0.73 / 0.72 / 0.76), down from 0.94 / 0.93 / 0.93.
- **Why B's first two axes are less stable.** They now explain almost the same variance (4.8% and 4.7%; the gap was 1.5 points in global-v5 and 0.6 in global-v6), so resamples rotate them into each other.
  - An additional bootstrap (40 resamples) measured the plane they span: its smallest principal-angle cosine with the reference plane is 0.975 (5th percentile 0.95).
  - **The plane is stable; the individual axes are not.**

### Pre-registered pairs
26 pairs were fixed before acquisition. Each figure is the rank among 281 neighbours in three models: style / meaning / bag-of-words.

**Within the period** (14 pairs):

| Pair | Ranks | Result |
|---|---|---|
| *La coscienza di Zeno* → Svevo's *Novella del buon vecchio* | 1/2/1 | recovered |
| Tozzi *Il podere* → *Giovani* | 1/1/2 | recovered |
| Deledda *Annalena Bilsini* → *La fuga in Egitto* | 1/2/2 | recovered |
| *Ciascuno a suo modo* → *Questa sera si recita a soggetto* | 2/4/1 | recovered |
| *Sei personaggi* → *Ciascuno a suo modo* | 5/4/5 | recovered |
| Gramsci → Rosselli | 5/2/3 | recovered |
| *Vestire gli ignudi* → *Enrico IV* | 5/11/2 | recovered; weaker in meaning |
| Gentile's manifesto → *La dottrina del fascismo* | 7/1/1 | recovered; strongest in meaning and bag-of-words |
| Rosselli → Turati | 10/9/3 | weaker |
| Deledda *Cosima* → Negri *Stella mattutina* | 22/3/9 | meaning |
| Pavese *Paesi tuoi* → *La spiaggia* | 7/26/1 | style and bag-of-words; weaker in meaning |
| Vivanti *Sorella di Messalina* → Guglielminetti *La porta della gioia* | 117/2/2 | meaning and bag-of-words, not style |
| *Uno, nessuno e centomila* → *La coscienza di Zeno* | 108/8/15 | meaning, not style |
| Marinetti *Scatole d'amore* → *La cucina futurista* | 9/166/8 | style and bag-of-words, not meaning |

**Across periods** (12 pairs):

| Pair | Ranks | Result |
|---|---|---|
| *La cucina futurista* → *I manifesti del futurismo* | 1/1/1 | recovered |
| Negri *Stella mattutina* → *Le solitarie* | 1/1/1 | recovered |
| *Uno, nessuno e centomila* → *Il fu Mattia Pascal* | 6/1/1 | recovered |
| Tozzi *Il podere* → *Tre croci* | 2/4/1 | recovered |
| Deledda *Annalena Bilsini* → *La madre* | 2/5/1 | recovered |
| *Sei personaggi* → *Così è (se vi pare)* | 2/8/4 | recovered |
| Panzini *Io cerco moglie!* → *La lanterna di Diogene* | 6/1/3 | recovered |
| *La dottrina del fascismo* → Corradini | 14/16/7 | weaker |
| *La coscienza di Zeno* → *Senilità* | 3/56/23 | style only |
| Vivanti *Sorella di Messalina* → *Naja tripudians* | 1/58/3 | style and bag-of-words, not meaning |
| *Paesi tuoi* → *I Malavoglia* | 11/40/71 | style, weakly |
| *Lavorare stanca* → Gozzano *I colloqui* | 48/16/17 | not recovered |

### Axes
Interpretations are in `config/axis_interpretations.yaml`.
- **A PC1:** verse ↔ prose (verse share −0.76).
  - The interwar political and critical prose (Gentile, Gramsci, Gobetti, Mussolini, *La cucina futurista*) now holds the prose end.
  - *Lavorare stanca* sits at the 94th percentile of verse works. It has almost no elisions (3rd percentile of verse), so its nearest works by style are prose: *Paesi tuoi*, *Notturno*, Deledda.
- **A PC2:** lyric ↔ dramatic dialogue. Five of Pirandello's interwar plays join Goldoni, *Liolà* and *Così è* at the dialogue end.
- **A PC3:** date, genre and edition entangled; no interpretation.
- **B PC1:** verse and love lyric ↔ history and politics. The interwar political texts join Sarpi and Guicciardini at the positive end.
- **B PC2:** political and doctrinal treatise ↔ novel of private life. *La dottrina del fascismo* holds the treatise end; Pavese and Capuana hold the novel end.
- **B PC3:** reflective and doctrinal prose (same sign as in global-v6). Mussolini, Tilgher and Turati join Belgioioso, Mazzini and Verri.
- B PC1 and PC2 should be read as a pair (see Stability).

## 5. Interpretation (tentative)

- **Authors stay recognisable across 1920.** Seven of the twelve cross-period pairs are recovered in all three models: Marinetti, Negri, Pirandello's novels and plays, Tozzi, Deledda, Panzini. In batch 5, only one of eight cross-period pairs was recovered in all models. Here the authors themselves span the boundary, so this mainly confirms that their texts are consistent.
- **Style and meaning separate several authors from themselves:**
  - *La coscienza di Zeno* is third-nearest to *Senilità* in style but 56th in meaning. Its meaning neighbours are *Il fu Mattia Pascal* (nearest) and *Uno, nessuno e centomila*.
  - Vivanti's two books are mutual nearest neighbours in style (1) but 58th in meaning. *Sorella di Messalina*'s meaning neighbours are Guglielminetti's two books and *Il piacere*.
  - In batch 5, *Mattia Pascal* and *Senilità* were far apart in every model. Now Zeno links Svevo to Pirandello in meaning, though not in style. This is consistent with a shared subject (a first-person narrator examining his own identity), which the meaning model can register and the style model cannot. It is one novel, and the reading is not tested further here.
- ***Scatole d'amore* is placed by subject.** Its sections ("Consigli a una signora scettica", "Cuori complicati", "Matrimonio ad aria compressa") are short love and marriage stories. In meaning they sit with Panzini, *Notturno* and love poetry of the late 19th and early 20th centuries (Stecchetti, Lara, Aganoor, Gozzano), and 166th from *La cucina futurista*. In style and bag-of-words they stay close to Marinetti's other prose (9 and 8). The pair was chosen for shared authorship and movement, which the meaning model does not reflect.
- **The political prose is grouped by kind, not by side.** Gentile's manifesto's four nearest works in meaning are *La dottrina del fascismo*, Rosselli, Gramsci and Turati: fascist and antifascist texts alike. Its next neighbours are the Risorgimento treatises (Gioberti, Cuoco, Mazzini, Balbo). The models register political-doctrinal prose as a genre. Nothing in these results bears on political position, and nothing should be read into it.
- **Meaning axis 2 stays level after about 1880.** The interwar novels score like the Realist and early-20th-century ones (0.09). Within the period, Pavese and Deledda score highest and Marinetti, Ojetti and Panzini lowest. If the axis measured only how close a text's Italian is to the encoder's training data, 1940s prose would be expected to score at least as high as 1880s prose. This adds to the batch-5 evidence for a subject-matter reading. The alternative, that modern standard Italian changed little after 1880, still predicts the same plateau.
- **The oldest frozen meaning models do not place interwar texts the way global-v7 does.** In medieval-v1 and global-v2, B agrees with global-v7 for only 41% and 53% of interwar works, less than style does. These sets' meaning axes were fitted on medieval and Renaissance texts. One possible reading is that they offer no direction for 20th-century subjects (political doctrine, modern domestic life), so projected texts are placed along axes that do not describe them. Projections of 20th-century works into those two sets should be read as "where this falls on medieval axes", not as a placement.
- ***Lavorare stanca* is verse that the style model reads as prose.** Pavese's long narrative lines lack the elisions and short words that mark traditional Italian verse. In style its nearest works are prose; in meaning they are Pascoli's *Myricae*, Tozzi's *Bestie* and *Notturno*. This is a limit of the style features, which encode the traditional verse language more than metre, rather than a fact about the poems.

## 6. Limitations and open items

- **Copyright:** the batch lacks the central writers of the period: Montale and the Hermetic poets, Moravia, Gadda, Vittorini, Silone. Interwar verse is one collection (*Lavorare stanca*). Alvaro becomes free on 1 January 2027; the others much later.
- **Not on Wikisource:** Gramsci's letters, Croce's manifesto, Gobetti's *Rivoluzione liberale*, Rosselli's *Socialismo liberale*, Pozzi, *Maria Zef*. Gramsci is represented by one notebook.
- **Unproofread transcriptions:** Ojetti, Gramsci.
- **Later editions:** several texts come from 1936–1967 printings (section 2).
- **Political texts:** short (Gentile 2,449 words, Turati 2,559, Mussolini 5,951) and sitting at the extremes of several axes. Their positions are reliable as positions of these texts. They should not be generalised to the political prose of the period.
- **Model B:** axes 1 and 2 nearly tie in explained variance. Read them as a plane, and compare their labels across versions with care.
- **Projections into medieval-v1 and global-v2** place 20th-century works on axes not built for them (section 5).
- **Web data:** 231 MB on disk across fourteen model versions. `sections.json` is now 12.5 MB and loaded at start; it should be split per set before public deployment.
- **The planned batches are complete.** Possible next steps, none started:
  - Alvaro, Papini and Buzzi after 1 January 2027;
  - gaps from other legal sources, after checking their terms;
  - a post-war batch, which copyright limits to authors who died before 1956 (e.g. Pavese's post-war novels, already catalogued);
  - splitting `sections.json` before deployment.
