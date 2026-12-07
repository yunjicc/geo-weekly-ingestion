"""Post-load QA: is this week complete and well-formed? Written as a short Markdown summary
that used to be pasted into the team's weekly page (now generated)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .loader import TABLE


def completeness(con: sqlite3.Connection, date: str, expected: dict[str, list[str]]) -> pd.DataFrame:
    """Rows per (product line, country) for the week, including expected combos with 0 rows."""
    got = pd.read_sql_query(
        f"SELECT line_of_business, country_code, COUNT(*) AS rows FROM {TABLE} "
        f"WHERE date = ? GROUP BY 1, 2", con, params=[date])
    want = pd.DataFrame([(lob, cc) for lob, ccs in expected.items() for cc in ccs],
                        columns=["line_of_business", "country_code"])
    out = want.merge(got, how="outer", on=["line_of_business", "country_code"]).fillna({"rows": 0})
    out["rows"] = out["rows"].astype(int)
    out["status"] = out["rows"].map(lambda n: "ok" if n else "MISSING")
    return out.sort_values(["line_of_business", "country_code"]).reset_index(drop=True)


def citation_coverage(con: sqlite3.Connection, date: str) -> pd.DataFrame:
    """Per engine: answers with and without citations. An engine with zero citations
    everywhere usually means the export format changed, not that the engine stopped citing."""
    return pd.read_sql_query(
        f"SELECT engine, "
        f"SUM(CASE WHEN citation_type = 'cited' THEN 1 ELSE 0 END) AS cited, "
        f"SUM(CASE WHEN citation_type = 'not_cited' THEN 1 ELSE 0 END) AS not_cited, "
        f"SUM(CASE WHEN citation_type IS NULL THEN 1 ELSE 0 END) AS no_citation_rows "
        f"FROM {TABLE} WHERE date = ? GROUP BY engine ORDER BY engine", con, params=[date])


def write_summary(con, date: str, expected: dict, qa: dict, path: Path) -> pd.DataFrame:
    comp = completeness(con, date, expected)
    cov = citation_coverage(con, date)
    missing = comp[comp.status == "MISSING"]
    lines = [
        f"# Weekly load summary — {date}",
        "",
        f"- files loaded this run: {qa['files']}",
        f"- rows loaded this run: {qa['rows']:,}",
        f"- unique queries this run: {qa['unique_queries']}",
        f"- rows without a URL (answers with no citation): {qa['url_null']}",
        f"- product line × country combos: {len(comp) - len(missing)}/{len(comp)} present",
        "",
        "## Missing combinations" if len(missing) else "## All expected combinations present",
        "",
    ]
    if len(missing):
        lines += [missing.to_markdown(index=False), ""]
    lines += ["## Citation coverage by engine", "", cov.to_markdown(index=False), ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return comp
