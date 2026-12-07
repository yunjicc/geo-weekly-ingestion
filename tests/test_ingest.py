import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ingest import loader, report  # noqa: E402
from ingest.flatten import flatten_export, parse_filename  # noqa: E402

D = "2026-10-11"


def export(query="q1"):
    return {"data": [{"query": query, "queryType": "generic", "answers": [
        {"engine": "A", "date": D, "responseText": "t", "competitorsMentioned": ["Nova", "Orbit"],
         "citations": [{"url": "https://x.example", "domain": {"name": "x.example"}}],
         "citationsNotCited": [{"url": "https://y.example", "domain": {"name": "y.example"}}]},
        {"engine": "B", "date": D, "responseText": "no sources"},
    ]}]}


def write(tmp, name, data):
    p = tmp / name
    p.write_text(json.dumps(data))
    return p


def quiet(*_):
    pass


def test_flatten_one_row_per_citation_and_keeps_answers_without_sources():
    rows = flatten_export(export(), "Nova Fold", "us")
    assert [r["citation_type"] for r in rows] == ["cited", "not_cited", None]


def test_flatten_reads_old_and_new_field_name():
    old = flatten_export(export(), "Nova Fold", "us")[0]["brand_mentioned"]
    new_data = export()
    new_data["data"][0]["answers"][0]["brandsMentioned"] = new_data["data"][0]["answers"][0].pop("competitorsMentioned")
    assert old == flatten_export(new_data, "Nova Fold", "us")[0]["brand_mentioned"] == "Nova, Orbit"


def test_parse_filename():
    assert parse_filename("Orbit Flip-261011-CH.json") == ("Orbit Flip", "ch")


def test_reload_replaces_instead_of_duplicating(tmp_path):
    f = write(tmp_path, "Nova Fold-261011-us.json", export())
    con = sqlite3.connect(":memory:")
    loader.load_files(con, [f], log=quiet)
    loader.load_files(con, [f], log=quiet)
    assert con.execute("SELECT COUNT(*) FROM answers").fetchone()[0] == 3


def test_reloading_one_country_leaves_others_untouched(tmp_path):
    us = write(tmp_path, "Nova Fold-261011-us.json", export("us query"))
    ch = write(tmp_path, "Nova Fold-261011-ch.json", export("ch query"))
    con = sqlite3.connect(":memory:")
    loader.load_files(con, [us, ch], log=quiet)
    write(tmp_path, "Nova Fold-261011-ch.json", export("ch query v2"))
    loader.load_files(con, [ch], log=quiet)
    rows = dict(con.execute("SELECT country_code, GROUP_CONCAT(DISTINCT query) FROM answers GROUP BY 1"))
    assert rows == {"us": "us query", "ch": "ch query v2"}


def test_completeness_flags_missing_combination(tmp_path):
    f = write(tmp_path, "Nova Fold-261011-us.json", export())
    con = sqlite3.connect(":memory:")
    loader.load_files(con, [f], log=quiet)
    comp = report.completeness(con, D, {"Nova Fold": ["us", "kr"]})
    assert comp.set_index("country_code").status.to_dict() == {"kr": "MISSING", "us": "ok"}


def test_citation_coverage_counts(tmp_path):
    f = write(tmp_path, "Nova Fold-261011-us.json", export())
    con = sqlite3.connect(":memory:")
    loader.load_files(con, [f], log=quiet)
    cov = report.citation_coverage(con, D).set_index("engine")
    assert cov.loc["A", "cited"] == 1 and cov.loc["B", "no_citation_rows"] == 1
