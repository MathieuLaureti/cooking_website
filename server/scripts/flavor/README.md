# Flavor Bible PDF extract (vendored)

Classic *Flavor Bible* pairing extract from [LearningPythonByMyself/Flavor](https://github.com/MathieuLaureti/LearningPythonByMyself/tree/main/Flavor).

| File | Purpose |
|------|---------|
| `Extractor.py` | PyMuPDF layout parser → `data.json` |
| `bible.pdf` | Source PDF (classic edition) |
| `data.json` | Last extract output from that repo |
| `app.py` | Tkinter browser (expects a `json_handler` module not shipped here) |

**Dependency:** install [PyMuPDF](https://pypi.org/project/PyMuPDF/) (`import fitz`). Do **not** `pip install fitz` (wrong package).

```bash
pip install pymupdf
# or use the server app venv / requirements.txt (PyMuPDF==… is listed there)
```

Run from anywhere (paths resolve next to this script):

```bash
python server/scripts/flavor/Extractor.py --pdf server/scripts/flavor/bible.pdf
python server/scripts/flavor/Extractor.py --pdf server/scripts/flavor/vegetarian_bible.pdf
```

Default output: `data_<pdf-stem>.json` in this folder (override with `--out`).

### Layout debug (`--dump-spans`)

Writes `spans_<pdf-stem>.tsv` (`line_id`, `page`, `size`, `x`, `y`, `flags`, `text`) and prints a stderr summary (total lines, first classic-shaped title line, top sizes/x).

```bash
python server/scripts/flavor/Extractor.py --dump-spans \
  --pdf server/scripts/flavor/vegetarian_bible.pdf

python server/scripts/flavor/Extractor.py --dump-spans --candidates-only --limit 50 \
  --pdf server/scripts/flavor/vegetarian_bible.pdf
```

Use **`--edition vegetarian`** (not only `--start-line`): body text is at **x ≈ 72**, titles may span multiple lines / **x = 86.4**, and the list runs to **end of PDF** (~50k lines). Default **`--end-line 6462` was too short** — vegetarian default end is now “through EOF”.

**Vegetarian attribute blocks:** multi-line values (e.g. `Flavor:` wrapping) are merged using vertical gap; a **~32pt** jump (`y` in the TSV dump) starts the pairing list; `Flavor Affinities` is a explicit marker before affinity lines.

```bash
python server/scripts/flavor/Extractor.py --edition vegetarian \
  --pdf server/scripts/flavor/vegetarian_bible.pdf
```

Prod images do not copy `server/scripts/` (same as `ollama_run.py`); run on the host or in dev via `docker compose exec server` with `cd scripts/flavor`. The server image **does** bake `data_vegetarian_bible.json` and `qa_few_shot.json` for Laya prompts during admin QA runs.

### Vegetarian QA (bad extract cleanup)

| File | Purpose |
|------|---------|
| `qa_few_shot.json` | Few-shot examples for Laya `decide()` classification |
| `vegetarian_qa_preview.py` | TSV preview, no DB writes |
| `vegetarian_qa_enqueue.py` | Insert `match_checker_review` pending rows |

```bash
docker compose exec server python scripts/flavor/vegetarian_qa_preview.py
docker compose exec server python scripts/flavor/vegetarian_qa_enqueue.py --laya
```

See `docs/operations.md` and admin **Vegetarian pairing QA**.