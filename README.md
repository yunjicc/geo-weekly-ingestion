# GEO Monitoring — Weekly Ingestion (Collect · Flatten · Load)

> **Automated the weekly collection of AI-answer monitoring data: export per product line and country, flatten nested JSON into an analysis table, and load it into BigQuery.**
> One run covers 10+ product lines × up to 24 countries. Re-running a week replaces it without duplicates, and a single missing country can be reloaded on its own.

`Python` `Playwright` `Google Cloud Storage` `BigQuery` `pandas` `Streamlit` · Apr 2026 – Present · [한국어](README.ko.md)

---

## 1. Background and problem

GEO (Generative Engine Optimization) monitoring asks generative AI tools (ChatGPT, Gemini, Google AI Mode, …) a fixed set of prompts and measures how brands appear in the answers.
The raw data came from a third-party monitoring platform, exported **one JSON file per product line × country** from its dashboard.

- Hundreds of product line × country exports had to be downloaded and uploaded by hand every week
- Data was nested (query → answers → citations) and could not be aggregated directly
- Re-uploading a week created duplicates, and reloading a single missing country was hard
- Country files were hundreds of MB each, so processing many at once ran out of memory

## 2. Flow

```mermaid
flowchart LR
    A["Monitoring platform<br/>dashboard"] -- "① browser automation<br/>product line → date → export per country" --> B["JSON per country"]
    B -- "② upload" --> C[("Cloud Storage<br/>product / week folders")]
    C -- "③ one file at a time" --> D["Flatten nested JSON<br/>answer × citation = 1 row"]
    D --> E["(date, product line, country)<br/>DELETE → APPEND"]
    E --> F[("BigQuery")]
    F --> G["④ QA summary<br/>missing combos · citations per engine"]
    G --> H["Weekly report page updated"]
```

In production it runs from the "Weekly automation" tab of a Streamlit app: pick the date, product lines and storage location, then run.
The [pre-check pipeline](https://github.com/yunjicc/geo-precheck-pipeline) runs after the load.

## 3. Design decisions

**① Reuse the login session**
Logging in with a password every run kept hitting the platform's password-expiry screen. The run now reuses a saved session and logs in again only when the session has expired.
For menu items that automation could not select reliably (archived product lines), only that step waits for a human click; the run detects the dropdown closing and continues on its own.

**② Load per file: delete, then append (idempotent)**
Each file first deletes its (date, product line, country) rows, then appends. Re-running a week gives the same result, and one country file can be reloaded alone.

**③ Release memory per file**
The first version kept all rows to compute QA stats at the end. With country files of hundreds of MB, multi-country runs crashed.
Now each file keeps only the counters it needs and drops the raw JSON and flattened rows right after loading.

**④ Keep answers without citations as one row**
Flattening answer × citation would silently drop answers that cite nothing, shrinking the answer count. Those answers still produce one row with an empty citation.

**⑤ Tolerate changes on the platform side**
The platform once renamed its brand-mention field; the loader reads the new name first and falls back to the old one.
The same reason drives the per-engine citation check in the QA summary: an engine with zero citations everywhere almost always meant an export format change, not a real change in the engine.

## 4. Production issues fixed

| Symptom | Cause | Fix |
|---|---|---|
| Process died while loading several countries | Hundreds of MB per country accumulated in memory | Per-file processing, keep counters only |
| Brand-mention column loaded empty | Platform renamed the JSON field | Read the new field first, fall back to the old one |
| A product line returned 0 rows | Product-line casing differed between caller and stored values | Compare in lower case |
| Automated login blocked | Password-expiry screen | Reuse a saved session |
| One country missing in a week | That export failed | Reload only files matching a name filter |

## 5. Results

- 10+ product lines × up to 24 countries collected, flattened and loaded in one weekly run
- Re-running a week or reloading one country never creates duplicates
- Missing combinations and per-engine citation counts are checked right after the load and fed into the weekly report

## 6. How I used AI

- **Me**: mapped the manual workflow, defined inputs, outputs and failure handling per step, chose the idempotent load pattern and QA checks, diagnosed production issues
- **AI coding tools**: browser automation, flatten and load code, app screens
- **Verification**: row counts before and after reloads, distribution checks by country and engine, a written root cause and a guard in code for every incident

## 7. Run it

This repository is a **sanitized re-implementation** of production code that runs locally. SQLite stands in for BigQuery; brands and products are fictional.
The browser-automation export (step ①) is not included; the demo starts from fictional JSON in the same shape.

```bash
pip install -r requirements.txt
python -m pytest -q                                          # 7 tests
python run_demo.py --fresh --skip "Orbit Flip-261011-ch"     # a week with one country missing
python run_demo.py --only ch.json                            # reload only the Swiss files
python run_demo.py                                           # full re-run: replaced, not duplicated
```

```
MISSING product line × country:
line_of_business country_code  rows  status
      Orbit Flip           ch     0 MISSING

re-export those files, then reload only them, e.g. --only ch.json
```

| File | Role |
|---|---|
| `src/ingest/flatten.py` | Nested JSON → one row per answer × citation |
| `src/ingest/loader.py` | Per-file DELETE → APPEND, counters only |
| `src/ingest/report.py` | Missing combinations, citations per engine |
| `sample_data/generate.py` | Fictional JSON in the production shape |

