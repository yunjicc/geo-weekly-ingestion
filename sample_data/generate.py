"""Generate fictional exports in the same nested shape as the real monitoring platform.

    python sample_data/generate.py

Writes sample_data/export/<folder>/<yymmdd>/<Product Line>-<yymmdd>-<cc>.json
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).parent
DATE = "2026-10-11"
YYMMDD = DATE[2:].replace("-", "")
ENGINES = ["Chatbot A", "Search Mode"]
QUERIES = {
    "en": ["best foldable phone", "foldable phone battery life", "thinnest foldable 2026"],
    "ko": ["가장 좋은 폴더블폰", "폴더블폰 배터리", "가장 얇은 폴더블 2026"],
    "de": ["bestes faltbares handy", "faltbares handy akku", "dünnstes faltbares 2026"],
}
COUNTRY_LANG = {"us": "en", "kr": "ko", "de": "de", "ch": "de"}
PRODUCTS = {"Nova Fold": "nova", "Orbit Flip": "orbit"}


def answer(q, engine, rnd):
    return {
        "engine": engine, "date": DATE, "presence": rnd.random() > 0.3,
        "sentiment": rnd.choice(["positive", "neutral"]),
        "responseText": f"For '{q}', the Nova [Fold 3](https://nova.example/f3) is a strong pick.",
        "brandsMentioned": ["Nova", "Orbit"],
        "numberOfCitations": 2,
        "citations": [{"url": "https://techsite.example/x", "domain": {"name": "techsite.example"}},
                      {"url": f"https://www.youtube.com/watch?v=vid{rnd.randint(1, 3)}",
                       "domain": {"name": "youtube.com"}}],
        "citationsNotCited": [{"url": "https://blog.example/y", "domain": {"name": "blog.example"}}],
    }


def main():
    rnd = random.Random(7)
    for product, folder in PRODUCTS.items():
        for cc, lang in COUNTRY_LANG.items():
            data = {"data": [{"query": q, "queryType": "generic", "estimatedSearchVolume": rnd.randint(100, 9000),
                              "answers": [answer(q, e, rnd) for e in ENGINES]} for q in QUERIES[lang]]}
            # an answer with no citations must still become a row
            data["data"][0]["answers"].append({"engine": "Chatbot B", "date": DATE,
                                               "responseText": "No sources.", "citations": []})
            path = HERE / "export" / folder / YYMMDD / f"{product}-{YYMMDD}-{cc}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"exports written under {HERE / 'export'}")


if __name__ == "__main__":
    main()
