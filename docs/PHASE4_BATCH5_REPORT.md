# Phase 4, batch 5: early twentieth century (c. 1900–1918)

Date: 2026-12-03. Catalogue: `corpus/batches/early-20th.yaml`. Event log: `corpus/acquisition_log.jsonl`.

Computed results:
- `reports/validation.json`, `reports/comparability.json` and `reports/axes.json`;
- `reports/VALIDATION.md` and `reports/qa_early-20th.md`;
- `docs/COVERAGE.md`.

In this report, **computed** marks numbers produced by the pipeline. **Interpretation** marks readings of those numbers, which are always tentative.

## 1. Model versions before the batch

**Frozen.** The batch-4 models were frozen before refitting: global-v5 and realism-decadentism-v5 share the archive `data/archive/global-v5/` (inputs and all e5 embeddings). The tests reproduce both from it.

**New live sets:**
- global-v6: every period, the default view;
- early-20th-v6: batch 5 only (period `early-20th`).

**Projections.** There is one per frozen global set, and every base check reproduces the frozen coordinates exactly (error 0):

| Projection | Works projected |
|---|---:|
| `later-into-medieval-v1` | 215 |
| `later-into-global-v2` | 168 |
| `later-into-global-v3` | 124 |
| `later-into-global-v4` | 85 |
| `later-into-global-v5` (new) | 33 |

## 2. Research and acquisition

- **Research.** I checked the `Autore:` pages of 75 authors, recording subpage structure, proofreading level and the edition named in each Wikisource header.
- **Copyright.** Only authors who died before 1956 are in the public domain in Italy in 2026 (70 years from 1 January after death). Eleven planned authors are excluded on these grounds (Palazzeschi, Ungaretti, Saba, Rebora, Aleramo, Papini, Govoni, Moretti, Soffici, Sbarbaro, Jahier). Papini (died 1956) becomes free on 1 January 2027.
- **Pre-registration.** The 21 neighbour pairs below and one more leave-one-author-out author (Pirandello) were fixed in `atlante/validate.py` before any batch-5 text was acquired.
- **Acquired: 33 works, 1,127,210 words, 2,767 segments.** Every page was found (0 missing).

| Area | Works |
|---|---|
| Pirandello | *L'esclusa*, *Il fu Mattia Pascal*, *I vecchi e i giovani*, *Quaderni di Serafino Gubbio operatore*; *Così è (se vi pare)*, *Liolà* (plays) |
| Crepuscolari and lyric | Gozzano *La via del rifugio*, *I colloqui*; Corazzini *Liriche*; Onofri *Liriche*; Negri *Esilio*; D'Annunzio *Merope*; Michelstaedter *Poesie* |
| Novel, short prose, travel | Tozzi *Con gli occhi chiusi*, *Tre croci*, *Bestie*; Deledda *Marianna Sirca*, *La madre*; Serao *Suor Giovanna della Croce*; Negri *Le solitarie*; Guglielminetti *Le ore inutili*; Vivanti *Naja tripudians*; Panzini *La lanterna di Diogene*, *Viaggio di un povero letterato*; Morselli *Favole per i Re d'oggi*; Gozzano *Verso la cuna del mondo* |
| Theatre | Benelli *Tignola* (prose comedy) |
| Futurism, nationalism, *La Voce* | Marinetti and others, *I manifesti del futurismo*; Corradini *Sopra le vie del nuovo impero*; Slataper *I confini necessari all'Italia*; Michelstaedter *La persuasione e la rettorica*; Serra *Esame di coscienza di un letterato* |
| Memoir | D'Annunzio *Notturno* |

**Women authors:** 7 of the 33 works (Deledda ×2, Negri ×2, Serao, Guglielminetti, Vivanti). The atlas now holds 33 works by women.

**Catalogued without text (5, beside the 11 copyright exclusions):**
- Marinetti's *Manifesto del Futurismo*: contained in the 1914 collection, not acquired twice;
- Marinetti's *Zang Tumb Tuuum*, Slataper's *Il mio Carso*, Boine's *Il peccato*: not on it.wikisource;
- Marinetti's *Mafarka il futurista*: the Wikisource text is Decio Cinti's Italian translation of the French original; translations are not used.

**Editions.** Several texts come from later printings, as their Wikisource headers state: *L'esclusa* and *Mattia Pascal* (1919), *Serafino Gubbio* (the revised 1925 text of *Si gira...*), *Così è* (*Maschere nude*, 1918), Corazzini (1935), Vivanti (1921), *Tignola* (1911), Serra (*Scritti*, 1938). Each catalogue entry's date note says so.

**Liolà.** The edition prints Pirandello's Sicilian original and his Italian version. Only the Sicilian acts are used (flags `dialect`, `selection`).

## 3. Data quality: problems found and fixed

| Problem | Fix |
|---|---|
| ***Serafino Gubbio* extracted empty.** Its notebooks are titled "Note di Serafino Gubbio...", which matched the apparatus stop-heading "Note" and ended extraction at the first heading. | `STOP_HEADINGS` now stops at "Note", "Commento", "Varianti" etc. only when the heading is the bare word or is followed by a preposition ("Note al testo", "Commento alla..."); unit test with the earlier stops and the new title. Result: 61,640 words. |
| ***Tignola* extracted empty.** It was catalogued as a verse play and read with `verse_only`, but it is a prose comedy. | Catalogue entry corrected (form prose) and recipe changed to a plain tree crawl: 14,238 words. |
| Pages linked twice from the same index: 3 in Negri's *Esilio*, 3 in Marinetti, 1 in Corradini. | Dropped by the identical-section check and logged. |
| Liolà's Italian version would duplicate the play in another language. | Excluded in the recipe (Sicilian acts only). |

**Accepted flags:** one section with digits each in Michelstaedter's *Poesie* and in Marinetti; the "Introduzione" of Morselli's *Favole*, which is his own text; one short fable.

**Proofreading.** Two works rest on unproofread (25%) transcriptions: *Così è (se vi pare)* and *La persuasione e la rettorica* (flag `unproofread`).

## 4. Results (computed)

### Corpus and fit
- 248 works, 16,360,574 words, 46,128 segments, 34,950 passages.
- Explained variance of the first three axes:
  - global-v6 A: 18.3 / 11.0 / 7.4%;
  - global-v6 B: 4.9 / 4.3 / 2.9%;
  - early-20th-v6 A: 21.4 / 8.7 / 8.0%; B: 6.5 / 4.3 / 3.6%.

### What adding the batch changed
On the works the versions share:

| Comparison | Model | Mantel ρ | 5-NN Jaccard |
|---|---|---:|---:|
| global-v5 vs global-v6 (215 works) | A | 0.999 | 0.93 |
| global-v5 vs global-v6 (215 works) | B | 1.000 | 0.98 |
| global-v4 vs global-v6 (163 works) | A | 0.995 | 0.87 |
| global-v4 vs global-v6 (163 works) | B | 0.998 | 0.89 |
| global-v2 vs global-v6 (80 works) | A | 0.983 | 0.81 |
| global-v2 vs global-v6 (80 works) | B | 0.996 | 0.80 |

Adding 33 works barely moves the earlier structure. The batch-5 works in their own period model against global-v6: A Mantel 0.985 (5-NN 0.78), B 0.993 (5-NN 0.83).

### Projection agreement
Each projected work's nearest frozen-set work, read on the frozen axes, compared with the same in global-v6. Batch-5 works only (33):

| Projection | A | B |
|---|---:|---:|
| into global-v5 | 97% | 100% |
| into global-v4 | 85% | 97% |
| into global-v3 | 58% | 79% |
| into global-v2 | 58% | 79% |
| into medieval-v1 | 48% | 76% |

As in batch 4, agreement falls as the frozen set gets older, faster in style than in meaning.

### Period structure
- Style axis 3: period η² 0.31, date ρ +0.52, edition year ρ −0.17 (global-v5: 0.36, +0.59, −0.23).
- **Meaning axis 2 (treatise ↔ novel of private life) persists:** period η² 0.47, date ρ +0.59 (global-v5: 0.43, +0.50).
  - Within narrative prose (67 works) it correlates +0.70 with date (0.82 in global-v5 with 48 works).
  - **The 1900s novels do not extend the trend.** Mean score of narrative prose by period: medieval −0.01, Renaissance −0.01, Neoclassicism-Romanticism 0.03, Realism 0.10, Decadentism 0.11, early 20th century 0.10.
  - Within batch 5, the highest are Deledda's *Marianna Sirca*, Guglielminetti, Negri's *Solitarie* and *La madre* (0.14–0.15); the lowest are Morselli's fables, Panzini's two books and Pirandello's *I vecchi e i giovani* (0.02–0.07).
- Clustering recovers form (A: ARI 0.42) and genre (A: 0.24; B: 0.14). Period recovery stays weak (A: 0.14, null 95th percentile 0.01; B: 0.003).

### Stability
- **Removing one author at a time changes little.** All authors have 5-NN Jaccard ≥ 0.97 except Goldoni (0.94 in A) and Pirandello (0.95 in A; 0.99 in B).
- **UMAP:** work-level stability across seeds rose to 0.69 (0.56 in global-v5); trustworthiness is 0.87, against 0.77 for 3D PCA.
- Bootstrap loading congruence: A 0.99 / 0.99 / 0.98; B 0.94 / 0.93 / 0.93 (5th percentiles 0.77 / 0.78 / 0.82).

### Pre-registered pairs
21 pairs were fixed before acquisition. Each figure is the rank among 247 neighbours in three models: style / meaning / bag-of-words.

**Within the period** (13 pairs):

| Pair | Ranks | Result |
|---|---|---|
| *I colloqui* → *La via del rifugio* | 1/1/1 | recovered |
| *Marianna Sirca* → *La madre* | 1/1/1 | recovered |
| Panzini *Lanterna* → *Viaggio* | 2/1/1 | recovered |
| *L'esclusa* → *Mattia Pascal* | 1/4/3 | recovered |
| *Con gli occhi chiusi* → *Tre croci* | 2/4/1 | recovered |
| *Mattia Pascal* → *Serafino Gubbio* | 3/3/1 | recovered |
| *Notturno* → Tozzi *Bestie* | 8/2/8 | meaning |
| Guglielminetti → Negri *Le solitarie* | 39/1/1 | meaning and bag-of-words, not style |
| *I colloqui* → Corazzini | 34/7/7 | weaker; not style |
| Marinetti → Corradini | 15/35/2 | bag-of-words only |
| Corradini → Slataper | 24/206/6 | bag-of-words only; far apart in meaning |
| Michelstaedter → Serra | 31/30/1 | bag-of-words only |
| *Così è (se vi pare)* → *Liolà* | 243/222/245 | not recovered: among the most distant pairs in every model |

**Across periods** (8 pairs):

| Pair | Ranks | Result |
|---|---|---|
| Negri *Esilio* → *Fatalità* | 2/5/2 | recovered |
| *Liolà* → Verga's *Cavalleria* | 9/3/2 | meaning and bag-of-words |
| *La madre* → *Canne al vento* | 2/23/3 | style and bag-of-words, not meaning |
| Serao *Suor Giovanna* → *Fantasia* | 1/17/10 | style |
| *Tre croci* → *Mastro-don Gesualdo* | 10/4/57 | meaning |
| *I colloqui* → *Castelvecchio* | 17/6/4 | bag-of-words; weaker |
| *Notturno* → *Il piacere* | 10/14/16 | weaker |
| *Mattia Pascal* → *Senilità* | 81/74/72 | not recovered |

### Axes
Interpretations are in `config/axis_interpretations.yaml`.
- **A PC1:** verse ↔ prose (verse share −0.76). *Liolà*, a prose play in Sicilian, sits at the verse end.
- **A PC2:** lyric ↔ dramatic dialogue (Pirandello's plays and *Tignola* join Goldoni and *Cavalleria*).
- **A PC3:** date and edition entangled; no interpretation.
- **B PC1:** verse and love lyric ↔ history and politics (Slataper joins the historians).
- **B PC2:** political and doctrinal treatise ↔ novel of private life (as in global-v5).
- **B PC3:** reflective and doctrinal prose (sign flipped; Michelstaedter joins Beccaria and Verri).

## 5. Interpretation (tentative)

- ***Liolà* is placed by its language, not its author.** It is far from *Così è* in every model (ranks 222–245 of 247), but close to Verga's *Cavalleria rusticana* in meaning and bag-of-words (3 and 2). In style it sits at the verse end of axis 1 although it is prose. The text was checked and is the clean Sicilian original. This matches what earlier batches showed for Basile, Belli and Goldoni's Venetian plays: in these models, a dialect text is placed by its spelling and vocabulary before its author.
- **Pirandello's novels hold together** (*L'esclusa*, *Mattia Pascal*, *Serafino Gubbio*: ranks 1–4), and Pirandello is the second author after Goldoni whose removal changes the style model most (0.95). This is consistent with his corpus mixing novels, an Italian play and a Sicilian play.
- **Meaning axis 2 stops rising after about 1880.** If the axis only measured how close a text's Italian is to the encoder's training data, 1900s prose would be expected to score at least as high as 1880s prose and probably higher. Instead the early-20th-century novels match the Realist ones, and within the period the novels of domestic and inner life (Deledda, Negri, Guglielminetti) score above Panzini's two books and Pirandello's historical novel. This is more consistent with a subject-matter reading than before. It does not settle the question: modern standard Italian may simply have changed little after 1880, which would produce the same plateau.
- **Political and essay prose is grouped by words, not meaning.** Marinetti → Corradini, Corradini → Slataper and Michelstaedter → Serra are close in bag-of-words (ranks 1–6) but not in meaning (30–206). Slataper's essay is a military-geographic argument about frontiers, and in meaning it sits with the historians (B axis 1), not with Corradini's imperialism. The pairs were chosen for shared milieu (*La Voce*, nationalism), which the meaning model does not reflect.
- ***Mattia Pascal* and *Senilità* are not close** in any model (ranks 72–81). Their link (the modernist novel of identity) is a critical category, not a shared subject or style that these models capture.
- **Continuity across the turn of the century holds for some authors** (Negri, Deledda in style, Serao in style, Tozzi → Verga in meaning) but not for Gozzano → Pascoli or *Notturno* → *Il piacere*.

## 6. Limitations and open items

- **Copyright:** the batch lacks the central poets of the period (Palazzeschi, Ungaretti, Saba, Rebora) and Aleramo. Papini and Buzzi become free on 1 January 2027.
- **Not on Wikisource or unusable:** *Zang Tumb Tuuum*, *Il mio Carso*, Boine; *Mafarka* only in translation.
- **Unproofread transcriptions:** *Così è (se vi pare)* and *La persuasione e la rettorica*.
- **Later editions:** several texts come from later printings (section 2); *Serafino Gubbio* is the 1925 revision.
- **Dialect:** *Liolà* is placed by language. Cross-author comparisons involving dialect works should use bag-of-words with caution and meaning with more caution.
- **Meaning axis 2** follows date within prose up to about 1880 and then levels off; its meaning is still undecided (section 5).
- **Web data:** 191 MB on disk across twelve model versions. `sections.json` is now 12.2 MB and loaded at start; it should be split per set before public deployment.
