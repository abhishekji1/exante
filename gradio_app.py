"""ExAnte v2 website (Hugging Face ZeroGPU Space, Gradio): dashboard, prediction, case lookup, about, Metrics & Status."""
from __future__ import annotations

import html
import json
import os
from pathlib import Path

try:
    import spaces                      # must be imported before torch on ZeroGPU
except ImportError:                    # running outside Hugging Face
    class spaces:                      # noqa: N801
        @staticmethod
        def GPU(*args, **kwargs):
            return (lambda f: f) if not (args and callable(args[0])) else args[0]

import gradio as gr
import pandas as pd
from fastapi import HTTPException

from app import core
from app.dashboard import TEST_NAMES, Dashboard, cards
from app.guard import ip_from_forwarded
from app.llm_router import status_text


@spaces.GPU(duration=10)
def gpu_available():                   # ZeroGPU needs one GPU function; predictions run on the Space CPU
    import torch
    return torch.cuda.is_available()


dash = Dashboard(core.corpus, core.statutes, pd.read_csv(core.ART / "data" / "case_acts.csv"), core.PREDS)
PUBLISHED = json.loads((Path(__file__).parent / "app" / "published.json").read_text(encoding="utf-8"))
M = core.METRICS


def client_ip(request: gr.Request | None) -> str:
    if request is None:
        return "local"
    return ip_from_forwarded(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)


def esc(s) -> str:
    return html.escape(str(s or ""))


# ---------------------------------------------------------------- Predict
def case_line(c):
    mark = "🟢" if c["outcome"] == "Accepted" else "🔴"
    laws = f"<br><sub>Laws cited: {esc('; '.join(c['laws']))}</sub>" if c.get("laws") else ""
    return (f"<details><summary>{mark} <b>{esc(c['case_name'][:90])}</b> · {c['year'] or 'year unknown'} · {c['outcome']}</summary>"
            f"<sub>{c['case_id']} · {esc(c['case_type'])} · source {c['source']}</sub><br>{esc(c['excerpt'])}...{laws}</details>")


MODES = {"Auto-detect": "auto", "Pasted judgment": "judgment", "Facts or my situation": "facts"}


def predict(text, mode_label, request: gr.Request = None):
    try:
        res = core.predict(text or "", mode=MODES.get(mode_label, "auto"), client=client_ip(request))
    except ValueError as e:
        raise gr.Error(str(e))
    except HTTPException as e:
        raise gr.Error(e.detail)
    parts = []
    if res["input_kind"] == "description":
        parts.append("> ℹ️ Your text was rewritten as neutral facts and answered by the **facts-only model**. "
                     "Facts-only forecasts are honest but harder: give real weight to how the similar decided cases went.")
    out = f"Too close to call (leaning {res['label'].lower()})" if res["close_call"] else f"Appeal likely {res['label'].lower()}"
    v, rel = res["similar_vote"], res["reliability"]
    parts.append(f"## {out}\n**Confidence:** {res['confidence']:.0%} &nbsp;·&nbsp; **Chance the appeal is accepted:** "
                 f"{res['probability_accepted']:.0%} &nbsp;·&nbsp; **Similar decided cases accepted:** {v['accepted']} of {v['of']}")
    if rel and rel["test_accuracy"] is not None:
        where = ("PredEx test judgments" if res["track"] == "judgment" else
                 "FIRAC 2024-26 test facts (measured on case facts, not on rewritten descriptions)")
        parts.append(f"<sub>On {where}, this model was right {rel['test_accuracy']:.0%} of the time when its confidence "
                     f"was {rel['band']} ({rel['test_cases']:,} cases).</sub>")
    if res.get("facts"):
        parts.append(f"<details><summary><b>How your description was read (rewritten as facts)</b></summary>\n\n{esc(res['facts'])}\n\n</details>")
    for n in res["notes"]:
        parts.append(f"<sub>{esc(n)}</sub>")
    if res.get("explanation"):
        parts.append("### Explanation\n" + res["explanation"])
    if res["key_words"]:
        parts.append("### Words a simple keyword model links to this outcome\n<sub>From the TF-IDF baseline, not from the "
                     "InLegalBERT model that made the prediction.</sub>\n\n" + esc(", ".join(res["key_words"])))
    ai = res["llm"][-1] if res["llm"] else None
    parts.append(f"<sub>Model: {res['model']}. " + (f"AI: {ai['provider']} · {ai['model']}. " if ai else "") +
                 f"Answered in {res['latency_ms'] / 1000:.1f} s. Academic project, not legal advice.</sub>")
    laws = "### Laws that may be relevant\n" + ("\n".join(f"- {esc(x['law'])} · cited in {x['cases']} of the similar cases"
                                                         for x in res["laws"]) or "_No Acts or Articles were found in the similar cases._")
    cases = "### Five most similar decided cases\n<sub>From any year; Case lookup shows only earlier ones.</sub>\n\n" + "\n".join(case_line(c) for c in res["similar_cases"])
    return "\n\n".join(parts), laws, cases


EXAMPLES = [
    ["My employer, a state electricity board, dismissed me after 12 years of service without holding any inquiry, saying my "
     "post was abolished. The High Court dismissed my writ petition. I want reinstatement with back wages.", "Facts or my situation"],
    ["The appellant was convicted under Section 302 of the Indian Penal Code by the Sessions Court on the testimony of a single "
     "eyewitness who was related to the deceased. The High Court confirmed the conviction. The appellant says the eyewitness "
     "was not present and the recovery of the weapon was not proved.", "Facts or my situation"],
]


# ---------------------------------------------------------------- Case lookup
def find_cases(q):
    hits = core.search(q or "")
    choices = [f"{h['case_name'][:90]} ({h['year'] or '?'}, {h['outcome']}) · {h['case_id']}" for h in hits]
    msg = (f"Showing the first {len(hits)} matches; type more of the name to narrow them." if len(hits) >= 20
           else f"{len(hits)} match(es)") if hits else ("No matching case." if q and len(q.strip()) >= 3 else "")
    return gr.update(choices=choices, value=choices[0] if choices else None), msg


def show_case(choice):
    if not choice:
        return ""
    try:
        d = core.case(choice.rsplit("· ", 1)[-1].strip())
    except KeyError:
        return "Case not found."
    c = d["case"]
    out = [f"## {esc(c['case_name'])}",
           f"**Outcome:** {c['outcome']} &nbsp;·&nbsp; **Year:** {c['year'] or 'Unknown'} &nbsp;·&nbsp; **Case type:** {esc(c['case_type'])}"
           f" &nbsp;·&nbsp; **Source:** {c['source']} ({c['case_id']})", esc(c["snippet"]) + "..."]
    if d["laws"]:
        out.append("**Laws cited:** " + esc("; ".join(x["law"] for x in d["laws"])))
    out.append("### Most similar earlier cases (decided in or before this case's year)\n" + "\n".join(case_line(s) for s in d["similar_cases"]))
    return "\n\n".join(out)


# ---------------------------------------------------------------- Metrics & Status
COLS = {"accuracy": "Accuracy", "macro_f1": "Macro F1", "macro_f1_ci95": "Macro F1 95% CI", "mcc": "MCC", "roc_auc": "ROC AUC",
        "recall_accepted": "Recall (accepted)", "recall_rejected": "Recall (rejected)", "ece": "Calibration error", "brier": "Brier", "n": "Cases"}


def metric_table(test_set):
    r = M["tests"].get(test_set, {}).get("models", {})
    rows = []
    for model, m in sorted(r.items(), key=lambda kv: -kv[1]["macro_f1"]):
        row = {"Model": model}
        for k, lab in COLS.items():
            v = m.get(k)
            row[lab] = f"{v[0]:.3f} to {v[1]:.3f}" if isinstance(v, list) else (None if v is None else (round(v, 4) if isinstance(v, float) else v))
        rows.append(row)
    return pd.DataFrame(rows)


def headline():
    t = M["tests"]
    g = lambda ts, mod, k="macro_f1": t.get(ts, {}).get("models", {}).get(mod, {}).get(k)
    v1, v2 = g("predex_test", "v1 InLegalBERT last-512 (deployed)"), g("predex_test", "v2 full")
    fx, fmaj = g("firac_2024", "v2 facts"), g("firac_2024", "Majority class")
    gap = M["comparisons"].get("leakage_gap_same_cases", {})
    mc = M["comparisons"].get("v2_full_vs_v1_on_predex_test", {})
    fmt = lambda x: "n/a" if x is None else f"{x:.3f}"
    c1, c2 = g("predex_test_clean", "v1 InLegalBERT last-512 (deployed)"), g("predex_test_clean", "v2 full")
    items = [("Full judgment: v2 macro F1", fmt(v2), f"v1 deployed: {fmt(v1)}; McNemar p = {mc.get('p_value', 'n/a')}. "
              f"Clean subset: v2 {fmt(c2)} vs v1 {fmt(c1)}"),
             ("Facts only (2024-26): v2 macro F1", fmt(fx), f"majority-class baseline: {fmt(fmaj)}"),
             ("Leakage gap, same cases", fmt((gap.get("full_judgment", {}).get("macro_f1") or 0) - (gap.get("facts_only", {}).get("macro_f1") or 0)) if gap else "n/a",
              f"full judgment {fmt(gap.get('full_judgment', {}).get('macro_f1'))} vs facts {fmt(gap.get('facts_only', {}).get('macro_f1'))} on {gap.get('cases', 0):,} cases"),
             ("Search corpus", f"{len(core.corpus):,}", "judgments, 1950 to 2026 (v1: 14,785)")]
    return cards(items)


def training_table():
    rows = []
    for name, t in M.get("training", {}).items():
        rows.append({"Model": f"v2 {name}", "Train rows": t.get("train_rows"), "Dev rows": t.get("dev_rows"),
                     "Epochs run": len(t.get("history", [])), "Dev macro F1 by epoch": ", ".join(f"{h['dev_macro_f1']:.3f}" for h in t.get("history", [])),
                     "Training (min)": t.get("train_minutes"), "Temperature": t.get("temperature"),
                     "Abstain below": t.get("abstain_below"), "Dev accuracy when answering 80%": t.get("dev_selective_accuracy_at_80pct")})
    return pd.DataFrame(rows)


def status_view():
    s = core.status()
    llm = s["llm"]
    prov = [{"Priority": p["priority"], "Provider": p["provider"], "State": p["state"],
             "Next model": next((m["model"] for m in p["models"] if m["state"] == "ready"), "-"), "Note": p.get("reason") or ""}
            for p in llm.get("providers", [])] if isinstance(llm, dict) else []
    a = llm.get("active") if isinstance(llm, dict) else None
    lat = s["latency"]
    info = cards([
        ("App version", s["app_version"], f"up {s['uptime_minutes']} min; loaded in {s['load_seconds']} s"),
        ("AI answering now", f"{a['provider']} · {a['model']}" if a else "none", f"{s['llm_calls_today']} of {s['llm_daily_budget']} AI calls used today"),
        ("Predictions served", str(lat["predict"]["requests"]), f"p50 {lat['predict']['p50_ms']} ms · p95 {lat['predict']['p95_ms']} ms (this session)"),
        ("Search index", f"{s['index']['cases']:,} cases", ", ".join(f"{k} {v:,}" for k, v in s["index"]["by_source"].items())),
        ("Models run on", s["model_device"].upper(), f"{s['torch_threads']} torch threads"),
        ("Models trained", (s["trained_utc"] or "")[:16] + " UTC", f"torch {s['env'].get('torch', '?')} · transformers {s['env'].get('transformers', '?')}"),
    ])
    return info, pd.DataFrame(prov or [{"Priority": "-", "Provider": "No LLM key configured", "State": "-", "Next model": "-", "Note": ""}])


_A = M.get("data_audit", {}).get("predex", {})
_R = _A.get("rows_with_text_by_split", {})
ABOUT = f"""
**Data.** {len(core.corpus):,} Supreme Court of India judgments from 1950 to 2026:
- **PredEx** (14,785 cases, Apache 2.0) for the full-judgment model, kept on the same test split as v1: {_R.get("train", 0):,} training, {_R.get("dev", 0):,} tuning and {_R.get("test", 0):,} test cases.
  {_R.get("train_removed_duplicate", 0):,} training cases were removed because they copied a tuning or test case (same text after
  ignoring spacing and punctuation, same opening or ending, or same case name). {_A.get("test_cases_with_a_copy_in_v1_train", 0):,} test
  cases had such a copy in v1's training data, so results are also reported without them (the "clean" PredEx test).
- **NyayaFacts** (TathyaNyaya, Apache 2.0): expert-written facts for 12,000+ of those cases.
- **FIRAC-APPEALS** (NLLP 2026, CC-BY 4.0): 37,894 appeals with leakage-reduced facts.
  Its cases decided from July 2024 on are the temporal test set.

**Two models, matched to what you give it.**
- **Pasted judgment:** a chunked InLegalBERT reads the opening of the judgment plus its last three 510-token chunks, and an attention layer weighs them.
  Reading in chunks beat last-512-token truncation in the ILDC benchmark paper.
- **Facts, or a situation in your own words:** the AI first rewrites the input as neutral facts.
  An InLegalBERT trained only on facts (FIRAC + NyayaFacts) then answers. It never saw the court's reasoning.

Both models' confidence is calibrated (temperature scaling). The 20% least confident results are marked *too close to call*.

**Similar decided cases.** Each case is turned into a vector (BGE-small) and also indexed by keywords (BM25). The two rankings are merged.
In Case lookup, only cases decided in or before the case's year are shown. A pasted case is never shown as its own match.

**Explanation.** A large language model writes it using only the prediction, the similar cases and their laws.
It is reached through a fallback router (Groq first, then OpenAI). Citations to cases that were not retrieved are removed automatically,
and Sections or Articles that are not in the similar cases or your text are flagged.

**Limits.**
- A full judgment still contains the court's own reasoning, so that score overstates a true forecast.
  The Metrics & Status tab measures this "leakage gap" on the same cases.
- FIRAC facts and labels are machine-generated (silver).
- Not legal advice.
"""

with gr.Blocks(title="ExAnte: Supreme Court judgment analytics") as demo:
    gr.Markdown("# ExAnte · Indian Supreme Court Judgment Analytics and Outcome Prediction\n"
                f"<sub>{len(core.corpus):,} judgments, 1950 to 2026 · v{core.APP_VERSION} · academic project, not legal advice. "
                "If the page was asleep it can take about a minute to wake.</sub>")
    badge = gr.Markdown()
    demo.load(lambda: f"<sub>{status_text()}</sub>", outputs=badge)
    with gr.Tabs():
        with gr.Tab("Dashboard"):
            with gr.Tabs():
                with gr.Tab("Overview"):
                    with gr.Row():
                        o_dec = gr.Dropdown(dash.decades, multiselect=True, label="Decade (empty = all)")
                        o_typ = gr.Dropdown(dash.types, multiselect=True, label="Case type (empty = all)")
                        o_src = gr.Dropdown(dash.sources, multiselect=True, label="Source (empty = all)")
                    o_cards = gr.HTML()
                    with gr.Row():
                        o_f1, o_f2 = gr.Plot(), gr.Plot()
                    with gr.Row():
                        o_f3, o_f4 = gr.Plot(), gr.Plot()
                    with gr.Row():
                        with gr.Column():
                            o_f5 = gr.Plot()
                        with gr.Column():
                            o_tk = gr.Markdown()
                    o_out = [o_cards, o_f1, o_f2, o_f3, o_f4, o_f5, o_tk]
                    for w in (o_dec, o_typ, o_src):
                        w.change(dash.overview, [o_dec, o_typ, o_src], o_out)
                    demo.load(dash.overview, [o_dec, o_typ, o_src], o_out)
                with gr.Tab("Laws and case types"):
                    with gr.Row():
                        l_dec = gr.Dropdown(dash.decades, multiselect=True, label="Decade (empty = all)")
                        l_typ = gr.Dropdown(dash.types, multiselect=True, label="Case type (empty = all)")
                        l_src = gr.Dropdown(dash.sources, multiselect=True, label="Source (empty = all)")
                    l_cards = gr.HTML()
                    with gr.Row():
                        l_f1, l_f2 = gr.Plot(), gr.Plot()
                    with gr.Row():
                        l_f3, l_f4 = gr.Plot(), gr.Plot()
                    l_tk = gr.Markdown()
                    l_out = [l_cards, l_f1, l_f2, l_f3, l_f4, l_tk]
                    for w in (l_dec, l_typ, l_src):
                        w.change(dash.laws, [l_dec, l_typ, l_src], l_out)
                    demo.load(dash.laws, [l_dec, l_typ, l_src], l_out)
                with gr.Tab("Model performance"):
                    with gr.Row():
                        m_ts = gr.Dropdown([(TEST_NAMES[t], t) for t in dash.test_sets], value=dash.test_sets[0], label="Test set")
                        m_sel = gr.Dropdown(dash.models_for(dash.test_sets[0]), value=dash.models_for(dash.test_sets[0])[0], label="Model")
                    m_cards = gr.HTML()
                    m_f1 = gr.Plot()
                    with gr.Row():
                        m_f2, m_f3 = gr.Plot(), gr.Plot()
                    m_f4 = gr.Plot()
                    m_out = [m_cards, m_f1, m_f2, m_f3, m_f4]
                    m_ts.change(lambda ts: gr.update(choices=dash.models_for(ts), value=dash.models_for(ts)[0]), m_ts, m_sel,
                                api_visibility="private").then(dash.models_page, [m_ts, m_sel], m_out, api_visibility="private")
                    m_sel.change(dash.models_page, [m_ts, m_sel], m_out, api_name="models_page")
                    demo.load(dash.models_page, [m_ts, m_sel], m_out)

        with gr.Tab("Predict an outcome"):
            gr.Markdown("Paste the text of a judgment, **or** give the facts or describe a situation in your own words. "
                        "Nothing you type is stored.")
            text = gr.Textbox(label="Your input", lines=10, max_length=core.MAX_CHARS,
                              placeholder="Paste judgment text, or describe what happened...")
            mode = gr.Radio(list(MODES), value="Auto-detect", label="What is this?")
            go = gr.Button("Predict", variant="primary")
            gr.Examples(EXAMPLES, [text, mode])
            result = gr.Markdown()
            with gr.Row():
                with gr.Column(scale=3):
                    cases_md = gr.Markdown()
                with gr.Column(scale=2):
                    laws_md = gr.Markdown()
            go.click(predict, [text, mode], [result, laws_md, cases_md], api_name="predict")

        with gr.Tab("Case lookup"):
            q = gr.Textbox(label="Search by case name or case ID (for example PX11990 or FX00010)")
            msg = gr.Markdown()
            pick = gr.Dropdown(label="Matches", choices=[], interactive=True)
            detail = gr.Markdown()
            q.submit(find_cases, q, [pick, msg], api_name="search")
            gr.Button("Search").click(find_cases, q, [pick, msg])
            pick.change(show_case, pick, detail, api_name="case")

        with gr.Tab("About the model"):
            gr.Markdown(ABOUT)

        with gr.Tab("Metrics & Status"):
            gr.Markdown("### Headline results (test cases the models never trained on)")
            gr.HTML(headline())
            gr.Plot(dash.f1_by_test())
            for ts in [t for t in TEST_NAMES if t in M["tests"]]:
                gr.Markdown(f"#### {M['tests'][ts]['label']}")
                gr.Dataframe(metric_table(ts), interactive=False, wrap=True)
            for key, what in (("v2_full_vs_v1_on_predex_test", "PredEx test cases"),
                              ("v2_full_vs_v1_on_predex_test_clean", "clean PredEx test cases (no copy in v1's training data)")):
                mc = M["comparisons"].get(key)
                if mc:
                    gr.Markdown(f"**v2 vs v1 on the same {mc['cases']:,} {what} (McNemar):** v2 right where v1 was wrong "
                                f"in {mc['b_right_a_wrong']:,} cases; v1 right where v2 was wrong in {mc['a_right_b_wrong']:,}; "
                                f"p = {mc['p_value']}.")
            gr.Plot(dash.risk_coverage())
            gr.Markdown("#### Training runs (Kaggle, 2x T4)")
            gr.Dataframe(training_table(), interactive=False, wrap=True)
            gr.Markdown(f"#### Published results for context\n<sub>{PUBLISHED['note']}</sub>")
            gr.Dataframe(pd.DataFrame(PUBLISHED["rows"]).rename(columns={"benchmark": "Benchmark", "model": "Model", "accuracy": "Accuracy",
                                                                         "macro_f1": "Macro F1", "source": "Source", "url": "Link"}),
                         interactive=False, wrap=True)
            gr.Markdown("### Live status")
            s_cards = gr.HTML()
            s_prov = gr.Dataframe(interactive=False, label="LLM priority list (fallback order)")
            gr.Button("Refresh status").click(status_view, outputs=[s_cards, s_prov])
            demo.load(status_view, outputs=[s_cards, s_prov])

if __name__ == "__main__":
    on_space = bool(os.environ.get("SPACE_ID"))           # a Space must listen on 0.0.0.0:7860
    host = os.environ.get("HOST") or os.environ.get("GRADIO_SERVER_NAME") or ("0.0.0.0" if on_space else "127.0.0.1")
    port = int(os.environ.get("PORT") or os.environ.get("GRADIO_SERVER_PORT") or 7860)
    demo.queue(default_concurrency_limit=2).launch(server_name=host, server_port=port)
