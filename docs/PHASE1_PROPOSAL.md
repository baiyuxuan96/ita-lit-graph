# Atlante della Letteratura Italiana — Phase 1: Research and Implementation Proposal

Status: draft for review · Scope: Italian vernacular literature from the origins to c. 1400.

This document covers the nine Phase 1 deliverables. Throughout, I separate three kinds of statement:

- **Decision**: what I recommend we do.
- **Risk / caveat**: what could make the results misleading.
- **To verify**: claims about external resources (licences, availability, model behaviour) that I have *not* yet checked against the source and that Phase 2 must confirm before anything depends on them.

---

## 0. Summary of the key decisions

1. **What the coordinates come from.** Only features computed from the texts go into the matrices that produce coordinates. Metadata (genre, movement, century) and hand-built lexicons are kept out of the input. They are used afterwards, as **probes** to interpret axes and **labels** to evaluate clusters. This keeps the map from simply restating the conventional classifications.
2. **The basic unit of analysis is the passage, not the book.** Every work is cut into passages of roughly equal size. Features and embeddings are computed per passage, and higher levels (section, work) are aggregates. This also controls for text length.
3. **Each work counts equally when the axes are fitted.** PCA is fitted on passages weighted by `1 / n_passages(work)`, so a very long work (Villani's *Nuova Cronica*, the *Decameron*) cannot set the axes on its own. Sections and passages are then projected into the same space.
4. **Nearest neighbours are computed in the full feature/embedding space**, never from the 3D coordinates. The 3D view is a projection that loses information, and the interface will say so.
5. **Verse versus prose will almost certainly dominate the stylistic map.** We report this rather than hide it, and we also provide within-form analyses (verse-only and prose-only PCA).
6. **"Original text" means the spelling of the critical edition used**, not the manuscript. Almost no freely usable diplomatic transcriptions exist. Edition and editor are recorded for every text and tested as a confound.
7. **Latin works are left out of the first corpus** (*De vulgari eloquentia*, *Monarchia*, *Secretum*, *Africa*, etc.). In a vernacular map they would form a trivial "Latin" cluster driven by language rather than by literature. A separate Latin layer is a possible extension (§2.4).
8. **Frontend: a static site**, with every analytical result precomputed by the Python pipeline and exported as JSON. The MVP uses Plotly.js for the 3D plot and needs no backend. It can be deployed on GitHub Pages or any static host.

---

## 1. Methodology for representing literary works numerically

### 1.1 Three tiers of features

Every feature is tagged with a tier. The interface shows the tier, so users can see which numbers are measurements and which are model outputs or interpretations.

| Tier | Meaning | Examples | Reliability on Old Italian |
|---|---|---|---|
| **M — measured** | Deterministic computation on the token/character stream | word length, MATTR, function-word frequencies, character n-grams, line length, rhyme repetition | High, but sensitive to the edition's spelling and punctuation |
| **A — automatic annotation** | Output of a trained statistical model | POS tags, lemmas, dependency depth, embeddings | Unknown or moderate; must be measured (§7) |
| **I — interpretive** | Depends on human-built categories or a classifier of a literary concept | religious-lexicon density, "allegory" scores, sentiment | Not objective. Never used to produce coordinates; used only to describe and probe |

### 1.2 Stylistic and linguistic features (Model A input)

Features are computed per passage (§6) and then aggregated.

**Lexical**
- Lexical diversity: **MATTR** (moving-average TTR, window = 500 tokens) and **MTLD**. Raw TTR is excluded because it depends on text length.
- Hapax ratio and Yule's K, computed on fixed-size samples.
- Mean and distribution of word length in characters (mean, standard deviation, share of words with ≥ 8 characters).
- Relative frequencies of the **most frequent words (MFW)**, which are mostly function words (the standard stylometric signal, as in Burrows' Delta). We use about the top 100–200, z-scored across the corpus.
- **Character 3-grams** (top-k): these capture orthography and morphology, and therefore regional variety *and* editorial conventions (see the risks below).

**Syntactic (tier A, from a tagger/parser)**
- POS distribution: noun/verb ratio, adjective rate, pronoun rate, rate of subordinating conjunctions.
- Mean dependency depth and share of subordinate clauses. Only reported if the parser proves acceptable on a manually checked sample (§7.3).

**Sentence and line structure**
- Sentence length (mean and standard deviation). *Caveat:* punctuation in medieval texts is **editorial**, so sentence boundaries reflect the modern editor. These features get a "punctuation-dependent" flag, and a sensitivity analysis checks whether removing them changes the map.
- For verse, the line is the reliable structural unit: mean tokens per line, enjambment proxy (share of lines not ending in punctuation, which is also editorial), stanza length.

**Prosodic (verse only)**
- Distribution of line length in orthographic syllables, with a documented approximation of synalepha. The aim is to tell endecasillabo, settenario and ottonario apart; reliability will be checked on known metres.
- Rhyme: share of lines whose final 2–3 characters rhyme with a line within a window, and a rhyme-scheme signature where it can be detected (terza rima, ottava, sonnet schemes).
- Alliteration rate: repeated initial consonants within a line.
- *Missing-data rule:* prose passages do not receive zeros for prosodic features. Prosody is a **separate block** that is used only in the verse-only analysis.

**Repetition and rhetoric (tier M, simple patterns only)**
- Anaphora: the same first word across consecutive lines or sentences.
- Lexical repetition rate within a passage.
- Vocatives/apostrophe proxy: `O` / `oh` followed by a noun.
- Interrogative and exclamatory rate (punctuation-dependent, so flagged).

**Not proposed for the MVP:** automatic detection of metaphor and figurative language. No method I know of is validated for Old Italian, and modern metaphor detectors would produce numbers that look precise but are not. If we add it later, it will be tier I.

### 1.3 Semantic and thematic features (Models B/C input)

- **Passage embeddings** from a multilingual sentence encoder (candidates in §4.2), mean-pooled to the section and work levels.
- **A bag-of-words baseline that does not use a neural model:** TF-IDF on normalised word forms, followed by truncated SVD (LSA). Its purpose is to check whether a pattern found in the embeddings is also present in the raw vocabulary, or whether the language model introduced it.
- **Topic model** (NMF or LDA on normalised, stop-word-filtered text): shown as *descriptive* themes with their top words. Topics are not used as coordinates.

**Interpretive probes (tier I).** These never produce coordinates. They are used to correlate with axes and to show in information panels:
- Lexicon densities for semantic fields: religious (`Dio, Cristo, peccato, anima, grazia, santo…`), love (`amore, donna, core, gentile…`), political/civic (`comune, parte, guerra, signore…`), philosophical (`ragione, intelletto, natura, virtù…`), mercantile. The lexicons are versioned files in the repository, so they can be criticised and changed.
- Sentiment is **deferred**. Modern Italian sentiment models have not been validated on Old Italian, and polarity is a weak concept for most of these genres.

**Literary and narrative characteristics (§3.3 of the brief).** These are only partly computable:
- Dialogue share: possible where the edition marks direct speech, but that marking is editorial and inconsistent.
- First- vs third-person narration: proxy from the rates of first- and third-person verb forms (needs the tagger).
- Abstract vs concrete language: a concreteness lexicon would have to be built for Old Italian. No validated one exists to my knowledge (**to verify**), so this is tier I, Phase 4.
- Character networks: these need named-entity recognition, which has not been validated on this material. Phase 4, and probably only for the narrative works.

### 1.4 Building the feature matrix

1. **Per-passage computation.** All passages have similar length (§6), so features measure *rates*, not totals. Length enters the mean only through how many passages a work has, and that is handled by weighting.
2. **Transforms.** MFW and n-gram frequencies are compositional data, so we apply a log or centred log-ratio transform before z-scoring. All other features are z-scored, with robust scaling (median/IQR) offered as a variant.
3. **Blocks.** The features are grouped into blocks: lexical, MFW, char-ngram, syntactic, structural, prosodic. Each block is scaled so that its total variance is equal, by dividing by √(block size). This is the weighting used in Multiple Factor Analysis. Without it, a 200-dimension MFW block would drown out 6 lexical features.
4. **Redundancy.** We drop one feature from every pair with |r| > 0.95 and log the drops. The variance inflation of each block is reported.
5. **Comparing feature sets.** Variants are defined in configuration: (a) all blocks; (b) no MFW/n-grams, i.e. only "interpretable" features; (c) no punctuation-dependent features; (d) original vs normalised spelling. The validation report compares the maps from these variants (§7).
6. **Reproducibility.** Every matrix is saved as Parquet, together with the configuration hash, the feature list, the lexicon versions and the git commit.

### 1.5 How works and sections get their numbers

- Passage vector: computed directly.
- Section vector (canto, poem, novella, chapter): mean of its passage vectors. For units shorter than one passage, such as a single sonnet, see §6.3.
- Work vector: **mean of its passage vectors, i.e. the centroid**. The interface describes it as "the average position of this work's passages, not a passage that exists." We also show each work's **dispersion** (the mean distance of its passages from the centroid), which is a measurable form of the internal variety the brief asks about.

---

## 2. Proposed initial corpus

### 2.1 Inclusion criteria

1. **Language:** vernacular Italo-Romance. Franco-Italian and Latin works are excluded or flagged.
2. **Date:** composed before about 1400.
3. **Representativeness:** covers the main traditions (Sicilian, Siculo-Tuscan, Stilnovo, comic-realistic, religious lyric and lauda, didactic/allegorical, prose narrative, chronicle, devotional prose), several regional varieties (Tuscan, Umbrian, Lombard/Veronese, Roman, Sicilian) and both verse and prose.
4. **Size:** each work needs at least about 3,000 tokens to give stable work-level stylometric figures (the threshold will be tuned in §7). Shorter authorial outputs are grouped into an author's *Rime*, and the grouping is explicitly marked as an **editorial collection**, not an authorial book.
5. **Balance:** at most 4 works per author in the core corpus.
6. **Availability:** a reliable digital text with known edition and known licence. Unknown availability is a **reason to postpone, not to substitute**.

### 2.2 Proposed works (49 candidates; Tier 1 is the core of 35 works for Phase 2)

Dates are conventional approximations from standard literary histories and will be checked against the edition used. "T1" = core, "T2" = included if a usable text is found.

**Origins and religious poetry**
| # | Author | Work | Date (approx.) | Form | Variety | Tier |
|---|---|---|---|---|---|---|
| 1 | Francesco d'Assisi | *Cantico di frate Sole* | c. 1224–26 | verse | Umbrian | T2 (too short alone; possibly grouped) |
| 2 | Jacopone da Todi | *Laude* | late 13th c. | verse | Umbrian | T1 |
| 3 | Anonymous | *Laudario di Cortona* | 2nd half 13th c. | verse | Tuscan-Umbrian | T2 |
| 4 | Bonvesin da la Riva | *Libro delle Tre Scritture* | late 13th c. | verse | Lombard (Milanese) | T1 |
| 5 | Giacomino da Verona | *De Jerusalem celesti* + *De Babilonia civitate infernali* | 2nd half 13th c. | verse | Veronese | T1 |

**Sicilian school and Siculo-Tuscan poets**
| 6 | Giacomo da Lentini | *Rime* | c. 1230s–40s | verse | Sicilian (mostly in Tuscanised copies) | T1 |
| 7 | Various | *Rime of the Sicilian school* (Pier della Vigna, Rinaldo d'Aquino, Guido delle Colonne, Stefano Protonotaro, …) | c. 1230–1260 | verse | Sicilian/Tuscanised | T1 (as an anthology unit) |
| 8 | Cielo d'Alcamo | *Rosa fresca aulentissima* | c. 1231–50 | verse | Sicilian/Southern | T2 (short) |
| 9 | Guittone d'Arezzo | *Rime* | c. 1250–1294 | verse | Aretine/Tuscan | T1 |
| 10 | Bonagiunta Orbicciani | *Rime* | mid–late 13th c. | verse | Lucchese | T2 |
| 11 | Chiaro Davanzati | *Rime* | 2nd half 13th c. | verse | Florentine | T2 |

**Stilnovo**
| 12 | Guido Guinizzelli | *Rime* | c. 1265–76 | verse | Bolognese/Tuscan | T1 |
| 13 | Guido Cavalcanti | *Rime* | c. 1280–1300 | verse | Florentine | T1 |
| 14 | Cino da Pistoia | *Rime* | c. 1290–1336 | verse | Pistoiese | T1 |
| 15 | Lapo Gianni, Gianni Alfani, Dino Frescobaldi | *Rime of minor stilnovisti* | c. 1290–1320 | verse | Florentine | T2 |

**Comic-realistic poetry**
| 16 | Rustico Filippi | *Rime* | 2nd half 13th c. | verse | Florentine | T1 |
| 17 | Cecco Angiolieri | *Rime* | c. 1280–1312 | verse | Sienese | T1 |
| 18 | Folgore da San Gimignano | *Sonetti* (mesi, semana) | early 14th c. | verse | Tuscan | T2 |

**Didactic, allegorical and encyclopaedic works**
| 19 | Brunetto Latini | *Tesoretto* | 1260s | verse | Florentine | T1 |
| 20 | (attrib. Dante, disputed) | *Il Fiore* | late 13th c. | verse | Florentine | T1 (authorship left open) |
| 21 | Ristoro d'Arezzo | *La composizione del mondo* | 1282 | prose | Aretine | T1 |
| 22 | Bono Giamboni | *Libro de' vizî e delle virtudi* | 2nd half 13th c. | prose | Florentine | T1 |
| 23 | Francesco da Barberino | *Reggimento e costumi di donna* | c. 1318–20 | verse/prose | Tuscan | T2 |
| 24 | Cecco d'Ascoli | *L'Acerba* | before 1327 | verse | Central/Marchigian-Tuscan | T1 |
| 25 | Fazio degli Uberti | *Dittamondo* | c. 1345–67 | verse | Tuscan | T2 |

**Dante (4)**
| 26 | Dante Alighieri | *Vita nuova* | c. 1292–95 | prosimetrum | Florentine | T1 |
| 27 | Dante Alighieri | *Rime* | c. 1283–1307 | verse | Florentine | T1 |
| 28 | Dante Alighieri | *Convivio* | c. 1304–07 | prose (+ canzoni) | Florentine | T1 |
| 29 | Dante Alighieri | *Commedia* (work → cantica → canto) | c. 1306–21 | verse | Florentine | T1 |

**Petrarca (2)**
| 30 | Francesco Petrarca | *Rerum vulgarium fragmenta* (*Canzoniere*) | c. 1336–74 | verse | Tuscan | T1 |
| 31 | Francesco Petrarca | *Triumphi* | c. 1351–74 | verse | Tuscan | T1 |

**Boccaccio (4)**
| 32 | Giovanni Boccaccio | *Filostrato* | c. 1335 | verse (ottava) | Florentine | T1 |
| 33 | Giovanni Boccaccio | *Teseida* | c. 1339–41 | verse (ottava) | Florentine | T1 |
| 34 | Giovanni Boccaccio | *Elegia di Madonna Fiammetta* | c. 1343–44 | prose | Florentine | T1 |
| 35 | Giovanni Boccaccio | *Decameron* (work → giornata → novella; *cornice* kept separate) | c. 1349–53 | prose | Florentine | T1 |
| — | Giovanni Boccaccio | *Ninfale fiesolano*, *Corbaccio* | 1340s / 1350s–60s | | | reserve (author cap) |

**Narrative prose and novellas**
| 36 | Anonymous | *Novellino* | c. 1280–1300 | prose | Florentine | T1 |
| 37 | Marco Polo / Rustichello | *Il Milione* (Tuscan version) | Tuscan version early 14th c. | prose | Tuscan (**translated from a Franco-Italian original**) | T1 (flagged) |
| 38 | Franco Sacchetti | *Trecentonovelle* | c. 1392–1400 | prose | Florentine | T1 |
| 39 | Ser Giovanni Fiorentino | *Il Pecorone* | begun 1378 | prose | Florentine | T2 |
| 40 | Giovanni Sercambi | *Novelle* | c. 1390s | prose | Lucchese | T2 |
| 41 | Antonio Pucci | *Cantari* (e.g. *Gismirante*) and/or *Centiloquio* | mid–late 14th c. | verse (ottava) | Florentine | T2 (see the control pair below) |

**Chronicles and history**
| 42 | Dino Compagni | *Cronica* | 1310–12 | prose | Florentine | T1 |
| 43 | Giovanni Villani | *Nuova Cronica* | c. 1322–48 | prose | Florentine | T1 (very long; weighting matters) |
| 44 | Anonimo Romano | *Cronica* | c. 1357–60 | prose | Roman | T1 |

**Devotional and moral prose**
| 45 | Domenico Cavalca | *Vite dei Santi Padri* (volgarizzamento) | 1st half 14th c. | prose | Pisan/Tuscan | T2 (flagged as translation) |
| 46 | Jacopo Passavanti | *Specchio di vera penitenza* | c. 1354–55 | prose | Florentine | T1 |
| 47 | Anonymous | *Fioretti di San Francesco* (from the Latin *Actus*) | c. 1370–90 | prose | Tuscan | T1 (flagged as derived from Latin) |
| 48 | Caterina da Siena | *Lettere* (selection) and/or *Dialogo* | 1370s | prose | Sienese | T1 |
| 49 | Paolo da Certaldo | *Libro di buoni costumi* | c. 1360s | prose | Florentine | T2 |

**Corpus balance in the core.** Dante, Petrarca and Boccaccio together account for 10 of about 35 core works (≈ 29%) but a much larger share of tokens. The per-work weighting (§0.3) neutralises the token imbalance when the axes are fitted. We will also show a leave-one-author-out analysis (§7) to measure how much the "Tre Corone" shape the space.

**Control pairs.** Some pairs are built in to test whether the models capture what we think they capture:
- **Villani's *Nuova Cronica* vs Pucci's *Centiloquio*.** The *Centiloquio* is a verse reworking of Villani's chronicle. Semantic models should place them close together, and stylistic models should place them far apart. If they don't, something is wrong.
- **Novellino vs Decameron vs Sacchetti**: three generations of the same genre.
- ***Il Fiore* vs Dante's works.** This is interesting because the attribution is disputed. The atlas will show distances and will **not** pronounce on authorship.
- **Translations / derived texts** (Milione, Fioretti, Cavalca): these test whether translation leaves a measurable trace.

### 2.3 Significant omissions and why

| Omitted | Reason |
|---|---|
| *De vulgari eloquentia*, *Monarchia*, Dante's *Epistole* and *Eclogues*; Petrarca's *Secretum*, *Africa*, *Familiares*; Boccaccio's *Genealogie* | Latin. These would form a language cluster that tells us nothing literary. A separate Latin layer is possible later (§2.4). The brief lists *De vulgari eloquentia* and the *Secretum*, so this is a deliberate departure, and it is up for discussion. |
| Franco-Italian original of the *Milione* (*Devisement dou monde*), Franco-Italian epics | Not Italo-Romance. They could be added as a flagged comparison group. |
| *Ritmo laurenziano*, *Ritmo cassinese*, *Placiti cassinesi* and other origins documents | Far below the length threshold. They could appear as annotated reference points without coordinates. |
| Compiuta Donzella | Only 3 sonnets survive: too short for stable features. We could include it inside a "Siculo-Tuscan anthology" unit, but that would dissolve the individual author. It is listed as a known gap, which also illustrates how the length threshold disadvantages minor and women authors. |
| Giovanni Villani's continuators (Matteo, Filippo Villani) | Author cap; may be added later. |
| Technical/mercantile texts (Pegolotti, *Pratica della mercatura*) | Outside the literary scope, though they would be useful as a non-literary baseline. |

### 2.4 Open choice: a Latin layer

The models could be extended to Latin works, using multilingual embeddings and a Latin tagger (for example the LiLa / LatinPipe ecosystem — **to verify**). The semantic models (B/C) *might* place Latin and vernacular works by the same author near each other, which would be interesting. The stylistic model (A) cannot be compared across languages. My recommendation is to defer this until after the MVP.

---

## 3. Data acquisition strategy

### 3.1 Candidate sources (all **to verify** per text in Phase 2)

| Source | What it offers | Licensing notes |
|---|---|---|
| **Wikisource (it)** | Many medieval works, often with links to page scans; can be downloaded through the MediaWiki API | Wiki text is CC BY-SA. The *underlying edition* must be identified, because some transcriptions reproduce editions that may still be protected (see below). |
| **Biblioteca Italiana** (Sapienza) | TEI-XML texts of a large part of the canon, with stated editions | Terms of use have historically restricted reuse. We need to read the current terms and probably ask permission. |
| **Liber Liber / Progetto Manuzio** | Plain text and e-book versions of many classics, with edition stated | Licences vary per text. |
| **Project Gutenberg** | Some major works (*Commedia*, *Decameron*, …), often older editions | Public domain in the US; the PG licence terms apply if the PG headers are kept. |
| **Corpus OVI dell'italiano antico** (OVI-CNR) | The best philological corpus of Italian before about 1375, lemmatised, with full bibliographic data | Searchable online but not, as far as I know, available for bulk download (**to verify**). **Recommendation: contact OVI** to ask for research access. That would solve both the edition-quality problem and the lemmatisation problem. |
| **DanteSearch** (Univ. Pisa) | Dante's works with lemma and morphological annotation | Terms to verify; very valuable as gold annotation for evaluating taggers. |
| Specialised digital editions (e.g. digital Decameron and Petrarca projects) | High-quality texts of single works | Terms per project. |

### 3.2 The edition problem (copyright and analysis)

- **Copyright.** A public-domain *work* does not make every *edition* free. Under Italian law (L. 633/1941, art. 85-quater, as I understand it) critical and scientific editions of public-domain works receive a related right for **20 years after publication**. So a critical text from, say, the 1960s would no longer be covered by that right. But the transcription's own licence, and any database terms, still apply. **To verify with the actual text, and ideally with legal advice, before the site is deployed publicly.** For each text, the manifest records the edition, the editor, the year, the source URL, the transcription licence, and the redistribution we are allowed (full text / excerpts / features only).
- **Analysis.** Different editors standardise u/v, i/j, accents, word separation and punctuation differently. Character n-grams and punctuation-based features may therefore **cluster by editor rather than by author**. We record the editor for every text and run an explicit "edition confound" test (§7).

### 3.3 Pipeline for acquisition

1. A source adapter per site (Wikisource API, Biblioteca Italiana TEI, Liber Liber text, Gutenberg text). Each adapter writes the raw download **unchanged** to `data/raw/<work_id>/` together with the URL, retrieval date and SHA-256 checksum.
2. A per-work extraction recipe (YAML) removes the source apparatus (headers, footnotes, page numbers, editorial notes), maps the structure (cantos, poems, novelle) and logs every deletion.
3. Output: `data/texts/<work_id>/original.json`, a structured tree of units with original text, line numbers and any notes about editorial marks or lacunae.
4. Normalisation (§5.3) writes `normalised.json` with the same unit structure and a per-unit diff log.
5. Acquisition is resumable and idempotent. Adding a work means adding one manifest entry and one recipe.

**Practicalities:** polite rate limits, a generic User-Agent, cached downloads, no scraping of sites whose terms forbid it.

---

## 4. Linguistic features vs semantic embeddings

### 4.1 Comparison

| | Model A: linguistic features | Models B/C: semantic embeddings |
|---|---|---|
| Measures | *How* a text is written: rhythm, function words, morphology, orthography, structure | (Approximately) *what* it is about: topics, concepts, situations |
| Interpretability | High: each axis is a known combination of named features | Low: dimensions have no names; interpretation is only possible indirectly, through probes |
| Sensitivity to spelling | High (this is partly the point, since it captures variety and edition) | Supposed to be lower, but this is not guaranteed for Old Italian and must be tested |
| Dependence on external models | None for tier M; a tagger for tier A | Fully dependent on a pre-trained model and its training data, which is mostly modern |
| Typical failure | Dominated by form (verse/prose) and by editorial conventions | Modern-language bias: archaic forms read as noise; meaning is projected through modern usage |

### 4.2 Choosing an embedding model for Old Italian

No widely used encoder was, to my knowledge, trained specifically on medieval Italian (**to verify** for recent releases). Candidates for an empirical comparison:

- Multilingual sentence encoders: **multilingual-e5** (base/large), **BGE-M3** (long context), **LaBSE**, **paraphrase-multilingual-mpnet**.
- Italian encoders (e.g. Italian BERT variants from dbmdz) with mean pooling.
- The **TF-IDF/LSA baseline** as a check that does not depend on a neural model.

Evaluation protocol before committing to one model (all measured on our corpus):
1. **Spelling robustness:** cosine similarity between the original and normalised versions of the same passage. This should be close to 1.
2. **Passage-identity retrieval:** given a passage from one edition, can the model retrieve the same passage from a different edition or spelling, where such pairs exist?
3. **Coherence within a work:** are passages from the same work closer to each other than to passages from other works of the same form? Higher is better, but only up to a point.
4. **Control pairs** (§2.2): the *Centiloquio* should be near Villani.
5. **Agreement with LSA:** report the rank correlation of pairwise distances. Very low agreement is a warning sign.

Context length: e5 truncates at 512 tokens, which matches our passage size (§6). BGE-M3 accepts longer inputs. Long works are therefore never embedded in one go; they are always split into passages and pooled.

Domain adaptation (Phase 4): continued masked-language-model pretraining on a large Old Italian corpus (e.g. with OVI access) might improve the embeddings. This is a research task in its own right.

---

## 5. Historical Italian: NLP challenges

### 5.1 The problems

- **Spelling variation** within and between texts: `et/e`, `ch/c` before a/o/u, `k`, `ç/z`, `y`, `h` (`ho/o`, `huomo/uomo`), double consonants, `-tione/-zione`, `ll/gl`, `ki/chi`.
- **Regional varieties:** Sicilian vowel systems and Tuscanised copying; Lombard and Veronese morphology; Romanesco; Umbrian.
- **Archaic morphology and syntax:** enclisis (`dissemi`), the Tobler–Mussafia law, the `-ro` verb endings, verb-second word order.
- **Latinisms and Latin insertions** in otherwise vernacular texts (Convivio, Vita nuova, devotional prose). These are detected and flagged, and a variant excludes them from the stylistic features.
- **Editorial layer:** punctuation, capitals, accents, apostrophes, and the restoration of lacunae.
- **Transmission:** the Sicilian poems survive mostly in Tuscan-copied manuscripts. Their "Sicilian" character in our texts is therefore partly Tuscan. The few texts that survive in Sicilian form (for example the poem by Stefano Protonotaro preserved by Barbieri) are flagged.

### 5.2 Tools

- **Tokenisation:** a custom rule-based tokenizer that handles apostrophes, enclisis and preposition-article contractions. It is tested on a hand-built sample.
- **Tagging and parsing:** Stanza/UDPipe Italian models are trained on modern treebanks. A UD treebank of Old Italian based on Dante's *Commedia* exists (**to verify** the name and version: "UD_Italian-Old"), and a model trained on it would be the natural candidate. *Risk:* a tagger trained on Dante performs best on Dante. This could make Dante look more "regular" than other authors. We measure accuracy per variety on a small manually annotated sample before using any tier-A feature.
- **Lemmatisation:** Commedia-trained or modern lemmatisers, compared against DanteSearch/OVI gold data where available.

### 5.3 Original and normalised text

- **Original** = the text as published by the chosen edition, never changed except for the documented removal of the apparatus.
- **Normalised** = a deterministic, rule-based transformation with a **versioned rule file**. Each rule has a name, a pattern, a replacement and a justification. Examples: `et → e`; `ch + [aou] → c`; `ç → z`; `j → i`; `-tione → -zione`; `h-` dropped in specific lexical items. Accents are normalised and the u/v distinction is enforced.
- Normalisation **does not change lexemes or morphology** (no `lo core → il cuore`). It reduces orthographic noise and does not translate.
- Each unit stores a diff log: which rule fired, where, and how many times. The interface can show a side-by-side view.
- **Use:** Model A runs on *original* text by default. Models B/C are run on *both* versions and compared, and the default for display is chosen from the validation results. Nothing is silently modernised: every displayed text says which version it is.

---

## 6. Hierarchical analysis

### 6.1 Units

Every text is a **tree of units** with variable depth:

```
work ─► (book/cantica/giornata) ─► section (canto, poem, novella, chapter) ─► passage
```

Examples:
- *Commedia*: work → cantica → canto → passage
- *Decameron*: work → giornata → novella → passage; the *cornice* (frame) is its own section type
- *Canzoniere*: work → poem → (passage only for long canzoni)
- *Vita nuova*: work → chapter (paragrafo) → prose/verse parts as separate sections, so prose and lyric can be compared inside the prosimetrum
- *Nuova Cronica*: work → book → chapter → passage

Data model (one table): `unit_id, work_id, parent_id, level, unit_type, order, label, n_tokens, n_lines, form (verse/prose), text_ref`.

### 6.2 Passage segmentation rules

- **Prose:** paragraph-aligned windows targeting about 400 tokens (range 250–600). Windows never cross section boundaries and break at paragraph or sentence ends.
- **Verse:** stanza-aligned windows targeting about 400 tokens, which is roughly 40–50 hendecasyllables. Terza rima is cut at tercet boundaries, ottava at octaves; sonnets are never split.
- Rules are deterministic and stored in configuration. A sensitivity test with 200- and 800-token windows is part of validation.

### 6.3 Units shorter than a passage (sonnets, short poems)

A single sonnet (≈ 100 tokens) is too short for reliable lexical-diversity or MFW statistics.
- **Semantic models:** short units are embedded directly. Embeddings work reasonably on short texts.
- **Stylistic model:** stable features are computed on groups of consecutive short poems (e.g. sequences of sonnets in the canzoniere's order) up to the target length. Individual poems receive only robust tier-M features (line length, rhyme, word length). The interface marks the rest as "not reliable at this size" instead of showing a noisy number.

### 6.4 Visual hierarchy

- Default view: one point per work, placed at its centroid.
- Selecting a work brings up its sections (and optionally its passages) in the *same* coordinate space. They are linked to the centroid by thin lines or a faint convex hull. Other works fade.
- Sections of different works can be shown together for comparison, for example the cantos of the *Paradiso* next to the chapters of the *Convivio*.
- A per-work "dispersion" indicator shows how internally varied the work is.

---

## 7. Dimensionality reduction, interpretation and validation

### 7.1 PCA (reference model)

1. Build the weighted passage-level matrix (§1.4).
2. Run weighted PCA: compute the weighted mean and covariance and take the SVD on rows scaled by √w. scikit-learn's PCA does not support sample weights, so this is a few lines of NumPy.
3. Report the explained variance of every component (scree plot). **Expected: three components will explain a modest share of the variance.** The interface displays it, e.g. "PC1–3 explain 31% of the variance". Neighbours are always computed in the full space.
4. Loadings: the top ± features per component, shown with their tier.
5. **Probe correlations:** correlate each PC with probes that were *not* used in fitting: date, verse/prose, log length, lexicon densities, genre labels, variety, edition/editor. Report r with bootstrapped confidence intervals.
6. **Interpretive labels** are only proposed when loadings and probes agree. Each label carries a confidence note, e.g. "PC2 ≈ verse–prose (r = 0.87 with form)". The interface's **exploratory mode** shows "PC1 (18.2%)" with its loadings; **interpretive mode** shows the tentative label with its evidence.

**Prediction to test, not assume:** for Model A, PC1 will be largely verse vs prose. If so, the verse-only and prose-only maps become the main ways to explore *stylistic* variation within each form. Option: a version of the matrix residualised on form.

### 7.2 Semantic PCA (Model B) and UMAP (Model C)

- **Model B:** the same weighted PCA on the passage embeddings (after centring; optionally removing the top "common direction", a known artefact of embeddings — test both).
- **Model C:** UMAP (n_components = 3, cosine metric, n_neighbors ∈ {15, 30, 50}, min_dist ∈ {0.1, 0.3}) fitted on passages. Work points are the centroids of their passages *in UMAP space*, labelled as a visual approximation only. UMAP is not linear, so a centroid in UMAP space is not the projection of the work's average embedding.
- **UMAP caveats, stated in the interface:** axes have no meaning; distances between clusters are unreliable; cluster sizes and densities are not meaningful; results depend on the seed and hyperparameters. We fix the seed, run 10 seeds, and report neighbourhood stability (Jaccard overlap of k-NN sets across seeds) and trustworthiness/continuity scores.

### 7.3 Validation plan (outputs go into a published validation report)

| Test | Method | What it tells us |
|---|---|---|
| PCA stability | Bootstrap over passages within works; Procrustes-aligned loadings; confidence ellipses per work | Whether the axes are real or noise |
| Length influence | Correlation of PCs with log(n_tokens); repeat with passages capped per work | Whether length leaks in |
| Original vs normalised | Procrustes distance and k-NN overlap between the two maps | Sensitivity to spelling |
| Edition confound | Probe correlation and k-NN purity by editor/edition | Whether we are mapping editors |
| Form confound | Probe correlation with verse/prose; within-form maps | Whether form dominates |
| Feature-set sensitivity | Compare maps for feature variants (§1.4.5) | Which features drive the structure |
| Model comparison | Mantel test / rank correlation of distance matrices between A, B, C and LSA | Where style and meaning agree and disagree |
| Author influence | Leave-one-author-out refits, then measure the shift of the remaining works | How much the Tre Corone shape the space |
| Clusters vs literary history | HDBSCAN/agglomerative clusters vs movement labels (ARI, NMI). Labels are used **only** for evaluation. | Agreement *and* disagreement are both reported as findings, not as success or failure |
| Tagger quality | Accuracy on a small manually checked sample per variety | Whether tier-A features can be trusted |
| Control pairs | Expected relationships (§2.2) | Basic sanity of the models |

**What proximity means.** The interface will always say which kind of similarity a distance measures: *stylistic* (Model A), *semantic* (B/C), or a literary-historical relationship (from metadata). It will never present proximity as evidence of influence or a direct historical connection.

---

## 8. Technical architecture

### 8.1 Components

```
corpus/manifest.yaml        metadata, sources, licences (human-curated, versioned)
corpus/recipes/*.yaml        per-work extraction and structure mapping

pipeline/ (Python 3.12 package "atlante")
  acquire/      source adapters → data/raw/ (immutable, checksummed)
  preprocess/   extraction, unit tree, normalisation rules → data/texts/
  segment/      passage segmentation → data/units.parquet
  features/     tier M/A/I features → data/features/*.parquet
  embed/        embedding models → data/embeddings/<model>/*.npy
  reduce/       weighted PCA, UMAP → data/reductions/<model>/
  validate/     tests of §7.3 → reports/validation/
  export/       compact JSON for the web → web/data/
config/*.yaml   all parameters; each run records the config hash and git commit

web/ (static site)
  index.html, app.js, styles.css; Plotly.js from a pinned CDN version
  data/ (exported JSON: works, units, coordinates per model, neighbours, loadings, metadata)
```

- **Run:** `python -m atlante run --all`, or per stage. Stages skip their work when inputs and config are unchanged (content hashes). Adding a work means one manifest entry, one recipe and a rerun.
- **Libraries:** pandas, numpy, scikit-learn, umap-learn, pyarrow, sentence-transformers / transformers (PyTorch, CPU is fine at this scale), stanza or udpipe, pyyaml, requests, pytest. Nothing more for the MVP.
- **Storage:** files (Parquet + JSON) are enough for thousands of works and units. A database is not justified until we need server-side queries.
- **Frontend:** no backend, because all similarity data is precomputed (k-NN lists per model and level). Plotly `scatter3d` uses WebGL and handles about 10⁴ points, which covers works plus sections plus passages for a corpus this size. If we later need a custom "star map" look or 10⁵ points, we move to Three.js. The data format stays the same.
- **Why not Next.js/React now:** the MVP needs no server, routing or build step, and Node is not currently installed on this machine. Plain ES modules keep it simple. React can come in Phase 4 if the UI state grows complex.

### 8.2 Licensing in the published app

Each work has a `redistribution` field (`full` / `excerpts` / `none`). The export step respects it: works marked `none` contribute coordinates and features but no text.

---

## 9. Development roadmap

**Phase 2 — corpus and pipeline**
1. Verify availability and licence for every T1 work and fill in the manifest; contact OVI and Biblioteca Italiana where it would help.
2. Source adapters, extraction recipes, unit trees, normalisation rules with tests.
3. Segmentation; tier-M features; tagger evaluation, then tier-A features if they pass.
4. Embedding-model comparison (§4.2) and choice; embeddings for both text versions.
5. Weighted PCA (A, B), UMAP (C), probe correlations, validation report v1.
*Exit criterion:* about 35 works processed from real texts, validation report published, every number reproducible from config.

**Phase 3 — MVP**
1. Static site: 3D map with model switch (A/B/C), hover, click → information panel, reset camera.
2. Search, filters and colour by century, author, genre, movement and variety (metadata used only for display).
3. Work expansion into sections; neighbours list per model; author view.
4. Methodology pages: what each model measures, how to read distances, the variance explained, the caveats.
5. End-to-end test in a browser with the real data.

**Phase 4 — expansion**
More works (T2, then the 15th century), passage-level exploration, cluster analysis, a chronological view/animation, domain-adapted embeddings, a possible Latin layer, design refinement, public deployment.

---

## 10. Open questions for you

1. **Latin works:** leave them out for now (my recommendation), or include a separate Latin layer from the start?
2. **OVI / Biblioteca Italiana:** do you want to contact them (or should I draft the message) to ask for research access? This would considerably improve text quality.
3. **Public deployment and texts:** should the public site show full texts where licences allow, or only excerpts plus links to the sources?
4. **Translations and derived texts** (Milione in Tuscan, Fioretti, Cavalca): include them flagged (my recommendation) or leave them out?
5. **Computing:** is a GPU available? On CPU, embedding the corpus will take a while (probably hours for the larger models) but is feasible.
