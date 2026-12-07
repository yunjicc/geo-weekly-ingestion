"""Stage 2 — load flattened rows into the warehouse, idempotently, one file at a time.

Production used BigQuery; this demo uses SQLite with the same pattern:
  for each export file:
      flatten -> DELETE rows with the same (date, product line, country) -> APPEND
      keep only small QA counters, then drop the rows

Re-running the same week replaces that week instead of duplicating it, and a single
missing country can be reloaded alone. Processing file by file keeps memory flat:
real exports were hundreds of MB per country.
"""
from __future__ import annotations

import gc
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from .flatten import COLUMNS, flatten_export, parse_filename

TABLE = "answers"


def ensure_table(con: sqlite3.Connection) -> None:
    cols = ", ".join(f'"{c}" TEXT' for c in COLUMNS)
    con.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} ({cols})")


def load_files(con: sqlite3.Connection, files: list[Path], log=print) -> dict:
    ensure_table(con)
    qa = {"files": 0, "rows": 0, "url_null": 0, "by_country": Counter(),
          "citation_types": defaultdict(set), "queries": set()}
    for i, path in enumerate(sorted(files), 1):
        product_line, country = parse_filename(path)
        rows = flatten_export(json.loads(Path(path).read_text(encoding="utf-8")), product_line, country)
        if not rows:
            log(f"  [{i}/{len(files)}] {path.name}: empty, skipped")
            continue
        keys = {(r["date"], r["line_of_business"], r["country_code"]) for r in rows}
        deleted = 0
        for d, lob, cc in keys:
            cur = con.execute(f"DELETE FROM {TABLE} WHERE date=? AND line_of_business=? AND country_code=?",
                              (d, lob, cc))
            deleted += cur.rowcount
        placeholders = ", ".join("?" for _ in COLUMNS)
        con.executemany(f"INSERT INTO {TABLE} VALUES ({placeholders})",
                        [tuple(_to_db(r[c]) for c in COLUMNS) for r in rows])
        con.commit()
        log(f"  [{i}/{len(files)}] {path.name}: {len(rows)} rows loaded"
            + (f" (replaced {deleted})" if deleted else ""))
        for r in rows:                       # QA counters only, rows are released below
            qa["rows"] += 1
            qa["by_country"][r["country_code"]] += 1
            qa["url_null"] += r["url"] is None
            qa["citation_types"][(r["country_code"], r["engine"])].add(r["citation_type"])
            qa["queries"].add(r["query"])
        qa["files"] += 1
        del rows
        gc.collect()
    qa["unique_queries"] = len(qa.pop("queries"))
    return qa


def _to_db(v):
    return None if v is None else str(v)
