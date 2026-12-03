# Atlante della Letteratura Italiana

An interactive 3D map of Italian literature, in which the position of each work comes from computational analysis of its text (stylometry, semantic embeddings, PCA/UMAP). It currently covers the vernacular literature from the origins to the Second World War (282 works, 17.5 M words), extended period by period in six batches.

**Status:** Phase 4, batches 1-6 are complete (Humanism and Renaissance; Baroque, Arcadia and Enlightenment; Neoclassicism, Romanticism and Risorgimento; Realism, Verismo, Decadentism and Symbolism; the early twentieth century; the interwar period): 282 works from the 13th century to about 1945, with versioned models (each earlier global model is kept frozen and later works are projected into it), period models and a coverage catalogue spanning all periods. Authors who died in 1956 or later are not included (copyright); see the status file.

- [Phase 1 proposal](docs/PHASE1_PROPOSAL.md): methodology, corpus plan, architecture
- [Phase 2 report](docs/PHASE2_REPORT.md): what was built, decisions, findings, limitations
- [Phase 3 report](docs/PHASE3_REPORT.md): the interactive atlas, what it shows and what it does not
- [Phase 4 strategy](docs/PHASE4_STRATEGY.md): expansion plan, sources, copyright, model versioning
- [Phase 4 report](docs/PHASE4_REPORT.md): the Renaissance batch, findings and limitations
- [Phase 4 batch 2 report](docs/PHASE4_BATCH2_REPORT.md): Baroque, Arcadia and Enlightenment
- [Phase 4 batch 3 report](docs/PHASE4_BATCH3_REPORT.md): Neoclassicism, Romanticism and Risorgimento
- [Phase 4 batch 4 report](docs/PHASE4_BATCH4_REPORT.md): Realism, Verismo, Decadentism and Symbolism
- [Phase 4 batch 5 report](docs/PHASE4_BATCH5_REPORT.md): the early twentieth century (Pirandello, crepuscolari, Futurism, *La Voce*)
- [Phase 4 batch 6 report](docs/PHASE4_BATCH6_REPORT.md): the interwar period (Pirandello, Svevo, Tozzi, Deledda, Pavese, political prose)
- [Phase 4 status](docs/PHASE4_STATUS.md): where the expansion stands and how to resume

## Public site

The published atlas (`site/`) shows the global model only (all periods, one map), with a year-range filter. Build it after an export and commit the result; GitHub Pages serves it through `.github/workflows/pages.yml` (repository settings: Pages, source "GitHub Actions"):

```powershell
.venv\Scripts\python -m atlante export
.venv\Scripts\python -m atlante.site
```

The full atlas with every model version (`web/`) needs the complete export in `web/data/`, which is not in the repository; serve it locally with `python -m http.server 8765 --directory web`. Pipeline data (`data/`, 3.8 GB) is not in the repository either.

Texts and excerpts come from it.wikisource.org under CC BY-SA 3.0; each section links to its source page.
- [Coverage](docs/COVERAGE.md): every catalogued work by period, movement, genre and status (generated)
- [Validation report](reports/VALIDATION.md): generated numbers
- [Corpus table](docs/CORPUS_TABLE.md): the medieval works with edition, source, licence and completeness (all works: coverage page and `corpus/editions.json`)
- [Pipeline](docs/PIPELINE.md): how to run and extend it

Principle: coordinates come only from features computed from the texts. Metadata and literary classifications (period, movement, genre) are used to interpret, filter and evaluate the map, never to place points on it.

```powershell
python -m venv .venv; .venv\Scripts\pip install -r requirements.lock.txt
.venv\Scripts\python -m atlante all
.venv\Scripts\python -m http.server 8765 --bind 127.0.0.1 --directory web   # then open http://127.0.0.1:8765/
```

Texts come from it.wikisource.org (CC BY-SA 3.0 / GFDL transcriptions); source editions are listed in `corpus/editions.json`.
