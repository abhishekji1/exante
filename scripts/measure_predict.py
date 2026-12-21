"""Time ExAnte's Gradio API end to end (what a visitor waits for), for the Performance Metrics PDF.

    python scripts/measure_predict.py --base-url http://127.0.0.1:7877 --environment local
    python scripts/measure_predict.py --base-url abhishek-1-gglacc/exante --environment live

Prediction calls use the LLM (rewrite and explanation), so they are kept to 5 per run. Search and the dashboard do not
call the LLM and get 20 and 5 calls. Writes docs/pdf-source/predict_timing_<environment>.json and .md.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

import pandas as pd
from gradio_client import Client

ROOT = Path(__file__).resolve().parent.parent
DESCRIPTIONS = [
    "My employer, a state electricity board, dismissed me after 12 years of service without holding any inquiry, saying my "
    "post was abolished. The High Court dismissed my writ petition. I want reinstatement with back wages.",
    "The landlord filed an eviction suit against a tenant claiming bona fide personal need. The trial court and the appellate "
    "court decreed eviction and the High Court dismissed the tenant's revision. The tenant has appealed.",
]


def timed(fn, *a, **k):
    t = time.perf_counter()
    fn(*a, **k)
    return (time.perf_counter() - t) * 1000


def summary(xs):
    xs = sorted(xs)
    pick = lambda q: xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]
    return {"n": len(xs), "first_ms": round(xs[0] if len(xs) == 1 else xs[0]), "p50_ms": round(statistics.median(xs)),
            "p95_ms": round(pick(0.95)), "max_ms": round(xs[-1])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--environment", required=True)
    a = ap.parse_args()
    c = Client(a.base_url, verbose=False)
    fc = pd.read_parquet(ROOT / "prepared" / "full_cases.parquet", columns=["case_id", "text", "split"])
    judgments = fc[fc["split"] == "test"].sample(3, random_state=21)
    res, raw = {}, {}
    raw["predict_judgment"] = [timed(c.predict, t, "Pasted judgment", api_name="/predict") for t in judgments["text"]]
    raw["predict_description"] = [timed(c.predict, d, "Auto-detect", api_name="/predict") for d in DESCRIPTIONS]
    raw["search"] = [timed(c.predict, q, api_name="/search") for q in ["state of punjab", "Saksena", "PX11990", "union of india",
                                                                         "municipal", "FX00010", "bank", "tax", "land", "kerala"] * 2]
    raw["dashboard_laws"] = [timed(c.predict, [], [], [], api_name="/laws") for _ in range(5)]
    for k, v in raw.items():
        res[k] = {**summary(v), "first_call_ms": round(v[0])}
    res["judgment_chars"] = [int(n) for n in judgments["text"].str.len()]
    out = {"environment": a.environment, "base_url": a.base_url, "measured_utc": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
           "results": res}
    d = ROOT / "docs" / "pdf-source"
    (d / f"predict_timing_{a.environment}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    names = {"predict_judgment": "Predict, pasted judgment (LLM explanation)", "predict_description": "Predict, description (LLM rewrite + explanation)",
             "search": "Case lookup search", "dashboard_laws": "Dashboard, laws page"}
    lines = [f"Measured {out['measured_utc']} UTC against {a.base_url} ({a.environment}), through the Gradio API as a visitor's browser calls it.", "",
             "| Call | Requests | First | p50 | p95 | Max |", "|---|---|---|---|---|---|"]
    for k, lab in names.items():
        r = res[k]
        lines.append(f"| {lab} | {r['n']} | {r['first_call_ms']:,} ms | {r['p50_ms']:,} ms | {r['p95_ms']:,} ms | {r['max_ms']:,} ms |")
    (d / f"predict_timing_{a.environment}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
