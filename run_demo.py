"""Weekly ingestion on fictional exports: flatten -> idempotent load -> QA summary.

    python run_demo.py --fresh                    # load the whole week
    python run_demo.py                            # run again: same row count (replaced, not duplicated)
    python run_demo.py --fresh --skip "Orbit Flip-261011-ch"   # simulate a missing country file
    python run_demo.py --only ch.json             # reload just the Swiss files
"""
import argparse
import shutil
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "src"))
from ingest import loader, report  # noqa: E402

DATE = "2026-10-11"
EXPECTED = {"Nova Fold": ["ch", "de", "kr", "us"], "Orbit Flip": ["ch", "de", "kr", "us"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true", help="start from an empty warehouse")
    ap.add_argument("--only", help="load only files whose name contains this text")
    ap.add_argument("--skip", help="leave out files whose name contains this text")
    args = ap.parse_args()

    export = HERE / "sample_data" / "export"
    if not export.exists():
        import runpy
        runpy.run_path(str(HERE / "sample_data" / "generate.py"), run_name="__main__")
    out = HERE / "output"
    if args.fresh and out.exists():
        shutil.rmtree(out)
    out.mkdir(exist_ok=True)

    yymmdd = DATE[2:].replace("-", "")
    files = sorted(export.rglob(f"*-{yymmdd}-*.json"))
    if args.only:
        files = [f for f in files if args.only.lower() in f.name.lower()]
    if args.skip:
        files = [f for f in files if args.skip.lower() not in f.name.lower()]

    con = sqlite3.connect(out / "warehouse.sqlite")
    print(f"loading {len(files)} file(s) for {DATE}")
    qa = loader.load_files(con, files)
    total = con.execute(f"SELECT COUNT(*) FROM {loader.TABLE} WHERE date = ?", [DATE]).fetchone()[0]
    print(f"\nwarehouse now holds {total:,} rows for {DATE}")

    comp = report.write_summary(con, DATE, EXPECTED, qa, out / "weekly_summary.md")
    missing = comp[comp.status == "MISSING"]
    print(f"summary: {out / 'weekly_summary.md'}")
    if len(missing):
        print("\nMISSING product line × country:")
        print(missing.to_string(index=False))
        print('\nre-export those files, then reload only them, e.g. --only ch.json')


if __name__ == "__main__":
    main()
