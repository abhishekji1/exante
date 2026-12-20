"""Interactive dashboard (Plotly): corpus overview, laws and case types, model performance, plus the Metrics & Status charts.

Every number shown, including the takeaways, is computed from the artifacts; nothing is typed in by hand.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

ACC, REJ = "#2e9e5b", "#d64545"
SEQ = ["#2a6fdb", "#f28e2b", "#59a14f", "#b07aa1", "#e15759", "#76b7b2", "#edc948", "#9c755f"]
LAYOUT = dict(template="plotly_white", margin=dict(l=10, r=10, t=50, b=10), height=380, font=dict(size=12),
              title_font=dict(size=15))
TEST_NAMES = {"predex_test": "PredEx test (full judgments)",
              "predex_test_clean": "PredEx test, clean (no copy in v1's training data)",
              "firac_2024": "FIRAC 2024-26 (facts only, temporal)",
              "nyayafacts_gold": "NyayaFacts expert facts (PredEx test cases)"}


def cards(items):
    cells = "".join(
        f'<div style="flex:1;min-width:150px;border:1px solid #e3e6ea;border-radius:10px;padding:12px 14px">'
        f'<div style="font-size:0.8em;color:#667">{k}</div><div style="font-size:1.55em;font-weight:600">{v}</div>'
        + (f'<div style="font-size:0.75em;color:#889">{s}</div>' if s else "") + "</div>"
        for k, v, *rest in items for s in [rest[0] if rest else ""])
    return f'<div style="display:flex;gap:10px;flex-wrap:wrap">{cells}</div>'


def empty(title):
    fig = go.Figure()
    fig.add_annotation(text="No cases for this filter", showarrow=False, font=dict(size=14))
    fig.update_layout(title=title, xaxis=dict(visible=False), yaxis=dict(visible=False), **LAYOUT)
    return fig


class Dashboard:
    def __init__(self, corpus: pd.DataFrame, statutes: pd.DataFrame, acts: pd.DataFrame, preds: pd.DataFrame):
        c = corpus.copy()
        c["length"] = c["length_band"].str.replace(r"^\d+\.\s*", "", regex=True)
        self.cases = c
        self.statutes = statutes.merge(c[["case_id", "outcome", "label"]], on="case_id")
        self.acts = acts.merge(c[["case_id", "label"]], on="case_id")
        self.preds = preds.merge(c[["case_id", "case_type", "decade_label"]], on="case_id", how="left")
        self.decades = sorted(d for d in c["decade_label"].unique() if d != "Unknown") + (["Unknown"] if (c["decade_label"] == "Unknown").any() else [])
        self.types = sorted(c["case_type"].unique())
        self.sources = sorted(c["source"].unique())
        self.length_order = list(c.sort_values("length_band")["length"].unique())
        self.test_sets = [t for t in TEST_NAMES if t in set(preds["test_set"])]

    def models_for(self, test_set):
        p = self.preds[self.preds["test_set"] == test_set]
        from sklearn.metrics import f1_score          # same order as the metric tables: best macro F1 first
        f1 = p.groupby("model").apply(lambda g: f1_score(g["true_label"], g["pred_label"], average="macro"))
        return list(f1.sort_values(ascending=False).index)

    def _filter(self, decades, types, sources):
        c = self.cases
        if decades:
            c = c[c["decade_label"].isin(decades)]
        if types:
            c = c[c["case_type"].isin(types)]
        if sources:
            c = c[c["source"].isin(sources)]
        return c

    # ---------- page 1: overview
    def overview(self, decades=None, types=None, sources=None):
        c = self._filter(decades, types, sources)
        titles = ["Cases per decade", "Acceptance rate by decade", "Acceptance rate by case type",
                  "Acceptance rate by judgment length", "Accepted vs rejected"]
        if c.empty:
            return (cards([("Total cases", "0")]),) + tuple(empty(t) for t in titles) + ("No cases for this filter.",)
        yrs = c["year"].dropna()
        head = cards([("Total cases", f"{len(c):,}"), ("Accepted", f"{int(c['label'].sum()):,}"),
                      ("Acceptance rate", f"{c['label'].mean():.1%}"), ("Median words", f"{c['word_count'].median():,.0f}"),
                      ("Years covered", f"{int(yrs.min())} to {int(yrs.max())}" if len(yrs) else "n/a")])
        order = [d for d in self.decades if d in set(c["decade_label"])]
        per = c.groupby(["decade_label", "outcome"]).size().reset_index(name="cases")
        f1 = px.bar(per, x="decade_label", y="cases", color="outcome", category_orders={"decade_label": order},
                    color_discrete_map={"Accepted": ACC, "Rejected": REJ}, title=titles[0])
        f1.update_layout(xaxis_title=None, yaxis_title="Cases", legend_title=None, **LAYOUT)
        rate = c[c["decade_label"] != "Unknown"].groupby("decade_label")["label"].agg(["mean", "size"]).reindex(
            [d for d in order if d != "Unknown"]).reset_index()
        f2 = px.line(rate, x="decade_label", y="mean", markers=True, title=titles[1], hover_data={"size": True})
        f2.update_traces(line_color=ACC, hovertemplate="%{x}: %{y:.1%}<extra></extra>")
        f2.update_layout(xaxis_title=None, yaxis_title=None, yaxis_tickformat=".0%", **LAYOUT)
        t = c.groupby("case_type")["label"].agg(rate="mean", cases="size").sort_values("rate").reset_index()
        f3 = px.bar(t, x="rate", y="case_type", orientation="h", text=t["rate"].map("{:.1%}".format),
                    hover_data={"cases": True, "rate": ":.1%"}, title=titles[2])
        f3.update_traces(marker_color="#2a6fdb", textposition="outside")
        f3.update_layout(xaxis_title=None, yaxis_title=None, xaxis_tickformat=".0%", xaxis_range=[0, max(0.8, t["rate"].max() + 0.12)], **LAYOUT)
        ln = c.groupby("length")["label"].agg(rate="mean", cases="size").reindex(
            [x for x in self.length_order if x in set(c["length"])]).reset_index()
        f4 = px.bar(ln, x="length", y="rate", text=ln["rate"].map("{:.1%}".format), hover_data={"cases": True}, title=titles[3])
        f4.update_traces(marker_color="#59a14f", textposition="outside")
        f4.update_layout(xaxis_title=None, yaxis_title=None, yaxis_tickformat=".0%", yaxis_range=[0, max(0.8, ln["rate"].max() + 0.12)], **LAYOUT)
        o = c["outcome"].value_counts().reset_index()
        f5 = px.pie(o, names="outcome", values="count", hole=0.55, color="outcome",
                    color_discrete_map={"Accepted": ACC, "Rejected": REJ}, title=titles[4])
        f5.update_traces(textinfo="percent+value")
        f5.update_layout(legend_title=None, **LAYOUT)
        return head, f1, f2, f3, f4, f5, self._overview_takeaways(c, rate, t)

    @staticmethod
    def _overview_takeaways(c, rate, t):
        b = [f"{len(c):,} judgments; {c['label'].mean():.1%} of appeals were accepted ({int(c['label'].sum()):,}) and "
             f"{1 - c['label'].mean():.1%} rejected."]
        r = rate.dropna()
        if len(r) >= 2:
            b.append(f"Acceptance moved from {r['mean'].iloc[0]:.0%} in the {r['decade_label'].iloc[0]} to "
                     f"{r['mean'].iloc[-1]:.0%} in the {r['decade_label'].iloc[-1]}.")
            busiest = r.sort_values("size").iloc[-1]
            b.append(f"The busiest decade in this selection is the {busiest['decade_label']} ({int(busiest['size']):,} cases).")
        if len(t) >= 2:
            b.append(f"{t['case_type'].iloc[-1]} appeals succeed most often ({t['rate'].iloc[-1]:.1%}) and "
                     f"{t['case_type'].iloc[0]} appeals least often ({t['rate'].iloc[0]:.1%}).")
        if c["source"].nunique() > 1:
            s = c.groupby("source")["label"].agg(["mean", "size"])
            b.append("By source: " + "; ".join(f"{k} {int(v['size']):,} cases, {v['mean']:.0%} accepted" for k, v in s.iterrows()) + ".")
        return "#### Key takeaways (this selection)\n" + "\n".join(f"- {x}" for x in b)

    # ---------- page 2: laws and case types
    def laws(self, decades=None, types=None, sources=None):
        c = self._filter(decades, types, sources)
        ids = set(c["case_id"])
        s, a = self.statutes[self.statutes["case_id"].isin(ids)], self.acts[self.acts["case_id"].isin(ids)]
        titles = ["Top 10 cited provisions", "Acts by number of cases", "Acceptance rate by Act", "Case types over the decades"]
        if c.empty or s.empty:
            return (cards([("Cases", f"{len(c):,}")]),) + tuple(empty(t) for t in titles) + ("No laws for this filter.",)
        head = cards([("Cases", f"{len(c):,}"), ("Cases citing a law", f"{s['case_id'].nunique():,}"),
                      ("Share citing a law", f"{s['case_id'].nunique() / len(c):.0%}"), ("Distinct provisions", f"{s['law'].nunique():,}")])
        top = s.groupby("law")["case_id"].nunique().nlargest(10).index
        tp = s[s["law"].isin(top)].groupby(["law", "outcome"])["case_id"].nunique().reset_index(name="cases")
        f1 = px.bar(tp, x="cases", y="law", color="outcome", orientation="h", category_orders={"law": list(top)[::-1]},
                    color_discrete_map={"Accepted": ACC, "Rejected": REJ}, title=titles[0])
        f1.update_layout(xaxis_title="Cases", yaxis_title=None, legend_title=None, **{**LAYOUT, "height": 420})
        ac = a.groupby("act")["case_id"].nunique().nlargest(12).sort_values().reset_index(name="cases")
        f2 = px.bar(ac, x="cases", y="act", orientation="h", text="cases", title=titles[1])
        f2.update_traces(marker_color="#2a6fdb", textposition="outside")
        f2.update_layout(xaxis_title="Cases", yaxis_title=None, **{**LAYOUT, "height": 420})
        ar = a.groupby("act")["label"].agg(rate="mean", cases="size")
        ar = ar[ar["cases"] >= min(100, max(10, len(c) // 150))].sort_values("rate").reset_index()   # every eligible Act
        shown = pd.concat([ar.head(6), ar.tail(6)]).drop_duplicates("act") if len(ar) > 12 else ar
        f3 = px.bar(shown, x="rate", y="act", orientation="h", text=shown["rate"].map("{:.0%}".format), hover_data={"cases": True},
                    title=titles[2] + (" (6 highest and 6 lowest)" if len(ar) > 12 else " (Acts with enough cases)"))
        f3.update_traces(marker_color=ACC, textposition="outside")
        f3.update_layout(xaxis_title=None, yaxis_title=None, xaxis_tickformat=".0%", xaxis_range=[0, 1], **{**LAYOUT, "height": 420})
        h = c[c["decade_label"] != "Unknown"]
        m = pd.crosstab(h["case_type"], h["decade_label"])
        f4 = px.imshow(m, text_auto=True, aspect="auto", color_continuous_scale="Blues", title=titles[3] + " (number of cases)")
        f4.update_layout(xaxis_title=None, yaxis_title=None, coloraxis_showscale=False, **{**LAYOUT, "height": 420})
        tk = [f"{s['case_id'].nunique():,} of {len(c):,} judgments ({s['case_id'].nunique() / len(c):.0%}) cite at least one "
              f"Section or Article we could detect, covering {s['law'].nunique():,} provisions.",
              f"Most cited provision: {top[0]} ({int(s[s['law'] == top[0]]['case_id'].nunique()):,} cases)."]
        if len(ar):
            tk.append(f"Among the {len(ar)} Acts with enough cases, appeals under the {ar['act'].iloc[-1]} succeed most often "
                      f"({ar['rate'].iloc[-1]:.0%}) and under the {ar['act'].iloc[0]} least often ({ar['rate'].iloc[0]:.0%}).")
        return head, f1, f2, f3, f4, "#### Key takeaways (this selection)\n" + "\n".join(f"- {x}" for x in tk)

    # ---------- page 3: model performance
    def models_page(self, test_set=None, model=None):
        test_set = test_set or self.test_sets[0]
        models = self.models_for(test_set)
        model = model if model in models else models[0]
        p = self.preds[(self.preds["test_set"] == test_set)]
        pm = p[p["model"] == model].copy()
        acc = pm["is_correct"].mean()
        from sklearn.metrics import f1_score
        head = cards([("Test set", TEST_NAMES.get(test_set, test_set).split(" (")[0]), ("Cases", f"{len(pm):,}"),
                      ("Accuracy", f"{acc:.1%}"), ("Macro F1", f"{f1_score(pm['true_label'], pm['pred_label'], average='macro'):.3f}"),
                      ("Accepted share", f"{pm['true_label'].mean():.1%}")])
        g = p.groupby("model").apply(lambda d: pd.Series({
            "Accuracy": d["is_correct"].mean(),
            "Macro F1": f1_score(d["true_label"], d["pred_label"], average="macro")}), include_groups=False).reset_index()
        long = g.melt(id_vars="model", var_name="metric", value_name="score")
        f1 = px.bar(long, x="model", y="score", color="metric", barmode="group", text=long["score"].map("{:.2f}".format),
                    category_orders={"model": models}, color_discrete_sequence=SEQ, title=f"All models on {TEST_NAMES.get(test_set, test_set)}")
        f1.update_traces(textposition="outside")
        f1.update_layout(xaxis_title=None, yaxis_title=None, yaxis_range=[0.3, 1], legend_title=None, **{**LAYOUT, "height": 420})
        cm = pd.crosstab(pm["true_label"].map({1: "Accepted", 0: "Rejected"}), pm["pred_label"].map({1: "Accepted", 0: "Rejected"})).reindex(
            index=["Accepted", "Rejected"], columns=["Accepted", "Rejected"], fill_value=0)
        f2 = px.imshow(cm, text_auto=True, color_continuous_scale="Blues", labels=dict(x="Predicted", y="Actual"), title=f"Confusion matrix: {model}")
        f2.update_layout(coloraxis_showscale=False, **LAYOUT)
        conf = np.maximum(pm["prob_accepted"], 1 - pm["prob_accepted"])
        pm["band"] = pd.cut(conf, [0.5, 0.6, 0.7, 0.8, 0.9, 1.0001], right=False, labels=["50-60%", "60-70%", "70-80%", "80-90%", "90-100%"])
        b = pm.groupby("band", observed=False)["is_correct"].agg(accuracy="mean", cases="size").reset_index()
        f3 = px.bar(b, x="band", y="accuracy", text=b["accuracy"].map(lambda v: "" if pd.isna(v) else f"{v:.0%}"),
                    hover_data={"cases": True}, title="Higher confidence, higher accuracy?")
        f3.update_traces(marker_color="#2a6fdb", textposition="outside")
        f3.update_layout(xaxis_title="Model confidence", yaxis_title=None, yaxis_tickformat=".0%", yaxis_range=[0, 1.05], **LAYOUT)
        t = pm.groupby("case_type")["is_correct"].agg(accuracy="mean", cases="size").sort_values("accuracy").reset_index()
        f4 = px.bar(t, x="accuracy", y="case_type", orientation="h", text=t["accuracy"].map("{:.0%}".format), hover_data={"cases": True},
                    title=f"Accuracy by case type: {model}")
        f4.update_traces(marker_color="#59a14f", textposition="outside")
        f4.update_layout(xaxis_title=None, yaxis_title=None, xaxis_tickformat=".0%", xaxis_range=[0, 1], **LAYOUT)
        return head, f1, f2, f3, f4

    # ---------- Metrics & Status charts
    def f1_by_test(self):
        from sklearn.metrics import f1_score
        rows = []
        for ts in self.test_sets:
            for m, d in self.preds[self.preds["test_set"] == ts].groupby("model"):
                rows.append({"test": TEST_NAMES[ts].split(" (")[0], "model": m,
                             "Macro F1": f1_score(d["true_label"], d["pred_label"], average="macro")})
        df = pd.DataFrame(rows)
        fig = px.bar(df, x="test", y="Macro F1", color="model", barmode="group", text=df["Macro F1"].map("{:.2f}".format),
                     color_discrete_sequence=SEQ, title="Macro F1 of every model on every test set")
        fig.update_traces(textposition="outside")
        fig.update_layout(xaxis_title=None, yaxis_range=[0.3, 0.95], legend_title=None, **{**LAYOUT, "height": 440})
        return fig

    def risk_coverage(self):
        rows = []
        for ts, m in [("predex_test", "v2 full"), ("predex_test", "v1 InLegalBERT last-512 (deployed)"),
                      ("firac_2024", "v2 facts"), ("nyayafacts_gold", "v2 facts")]:
            d = self.preds[(self.preds["test_set"] == ts) & (self.preds["model"] == m)]
            if d.empty:
                continue
            conf = np.maximum(d["prob_accepted"], 1 - d["prob_accepted"]).to_numpy()
            ok = d["is_correct"].to_numpy()[np.argsort(-conf)]
            for cov in np.linspace(0.2, 1, 17):
                k = max(1, int(round(cov * len(ok))))
                rows.append({"series": f"{m} | {TEST_NAMES[ts].split(' (')[0]}", "coverage": cov, "accuracy": ok[:k].mean()})
        df = pd.DataFrame(rows)
        fig = px.line(df, x="coverage", y="accuracy", color="series", markers=True, color_discrete_sequence=SEQ,
                      title="Answering fewer cases raises accuracy (risk-coverage)")
        fig.update_layout(xaxis_tickformat=".0%", yaxis_tickformat=".0%", legend_title=None, **{**LAYOUT, "height": 420})
        return fig
