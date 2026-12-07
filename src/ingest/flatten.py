"""Stage 1 — flatten the monitoring platform's nested JSON export into rows.

Export shape (one file per product line x country x week):
    {"data": [ {query, queryType, ..., answers: [ {engine, responseText, date, ...,
                                                   citations: [...], citationsNotCited: [...]} ]} ]}

One row per citation (cited / not_cited); an answer with no citations still gets one row,
so answer counts never silently drop.
"""
from __future__ import annotations

from pathlib import Path

COLUMNS = [
    "line_of_business", "country_code", "query", "query_type", "engine", "response_text",
    "date", "presence", "sentiment", "brand_mentioned", "number_of_citations",
    "citation_type", "url", "domain",
]


def parse_filename(path: str | Path) -> tuple[str, str]:
    """'Nova Fold-261011-us.json' -> ('Nova Fold', 'us')."""
    stem = Path(path).stem
    product_line, _date, country = stem.rsplit("-", 2)
    return product_line, country.lower()


def flatten_export(data: dict | list, product_line: str, country_code: str) -> list[dict]:
    items = data.get("data", []) if isinstance(data, dict) else data
    rows: list[dict] = []
    for item in items:
        base = {
            "line_of_business": product_line,
            "country_code": country_code,
            "query": item.get("query", ""),
            "query_type": item.get("queryType", ""),
        }
        for ans in item.get("answers", []):
            answer = {
                **base,
                "engine": ans.get("engine", ""),
                "response_text": ans.get("responseText", ""),
                "date": ans.get("date", ""),
                "presence": ans.get("presence"),
                "sentiment": ans.get("sentiment", ""),
                # the vendor renamed this field once; read the new name, fall back to the old one
                "brand_mentioned": ", ".join(ans.get("brandsMentioned") or ans.get("competitorsMentioned") or []),
                "number_of_citations": ans.get("numberOfCitations", 0),
            }
            cited = [("cited", c) for c in ans.get("citations", [])]
            not_cited = [("not_cited", c) for c in ans.get("citationsNotCited", [])]
            for ctype, c in cited + not_cited:
                rows.append({**answer, "citation_type": ctype, "url": c.get("url", ""),
                             "domain": (c.get("domain") or {}).get("name", "")})
            if not cited and not not_cited:
                rows.append({**answer, "citation_type": None, "url": None, "domain": None})
    return rows
