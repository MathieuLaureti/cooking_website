# Flavor Bible PDF extract (vendored)

Classic *Flavor Bible* pairing extract from [LearningPythonByMyself/Flavor](https://github.com/MathieuLaureti/LearningPythonByMyself/tree/main/Flavor).

| File | Purpose |
|------|---------|
| `Extractor.py` | PyMuPDF layout parser → `data.json` |
| `bible.pdf` | Source PDF (classic edition) |
| `data.json` | Last extract output from that repo |
| `data_vegetarian_bible.json` | Vegetarian edition extract (imported to Postgres) |
| `app.py` | Tkinter browser (expects a `json_handler` module not shipped here) |

**Dependency:** install [PyMuPDF](https://pypi.org/project/PyMuPDF/) (`import fitz`). Do **not** `pip install fitz` (wrong package).

```bash
pip install pymupdf
```

Run from anywhere (paths resolve next to this script):

```bash
python server/scripts/flavor/Extractor.py --pdf server/scripts/flavor/bible.pdf --edition classic
python server/scripts/flavor/Extractor.py --pdf server/scripts/flavor/vegetarian_bible.pdf \
  --edition vegetarian --out server/scripts/flavor/data_vegetarian_bible.json
```

Vegetarian layout: **Tips** callouts sit in an indented box (~x 75.6). The parser keeps absorbing Tips text, then starts the **pairing list** after `Botanical relatives` (including across page breaks). Multiline titles split on `and/or` line endings merge (e.g. APPLES + APPLESAUCE).

Prod images copy only `data_vegetarian_bible.json` into the server image for seeding. Other scripts here are dev/host tooling (same as `ollama_run.py`).

### Cleaning vegetarian JSON

Use the rules-based JSON clean toolkit (not the API):

[`../flavor_json_clean/README.md`](../flavor_json_clean/README.md)