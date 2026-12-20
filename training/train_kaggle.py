"""ExAnte v2 training on Kaggle (2x T4, internet on). Script kernel; no secrets needed (all sources are public).

Input : the private Kaggle dataset built by training/build_data.py (prepared/ plus code/exante_model.py)
Output: /kaggle/working/out  (downloaded with `kaggle kernels output`, then assembled into the Space's artifacts/)

Stages
  1. CPU (main process): majority + TF-IDF/LogReg baselines for both tracks, while
  2. GPU 0: chunked InLegalBERT on full PredEx judgments   (worker --train full)
     GPU 1: InLegalBERT on facts only (FIRAC + NyayaFacts)  (worker --train facts)
  3. GPU 0: v1 model (last 512 tokens) on the facts test sets, to show what v1 did with descriptions
  4. GPU 0: BGE-small embeddings + BM25 matrix for the similar-case search over the whole corpus
  5. metrics.json: every model on every test set, bootstrap CIs, McNemar v2 vs v1, leakage gap, timings
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

START = time.time()
SOFT_DEADLINE_H = float(os.environ.get("SOFT_DEADLINE_H", "9.5"))
SMOKE = os.environ.get("EXANTE_SMOKE", "0") == "1"        # tiny run to test the script end to end
BASE = "law-ai/InLegalBERT"
EMB = "BAAI/bge-small-en-v1.5"
V1_SPACE = "abhishek-1-gglacc/exante"
SEED = 42

_hits = glob.glob("/kaggle/input/**/audit.json", recursive=True) or glob.glob("prepared/audit.json")
INP = Path(_hits[0]).parent if _hits else Path("prepared")
OUT = Path("/kaggle/working/out") if Path("/kaggle/working").exists() else Path("out")
sys.path[:0] = [str(INP / "code"), str(INP)]          # exante_model.py may sit in code/ or flat (Kaggle upload)


def inp(rel: str) -> Path:
    """A prepared file, either nested (v1/x.csv) or flattened for upload (v1__x.csv)."""
    p = INP / rel
    return p if p.exists() else INP / rel.replace("/", "__")
CFG = {
    "full": dict(data="full_cases.parquet", text="text", max_chunks=4, epochs=3, lr=2e-5, head_lr=5e-4,
                 docs_per_step=2, accum=8, dev="dev", tests={"predex_test": "test"}),
    "facts": dict(data="facts_cases.parquet", text="text", max_chunks=2, epochs=3, lr=2e-5, head_lr=5e-4,
                  docs_per_step=8, accum=2, dev="dev", tests={"firac_2024": "test_firac", "nyayafacts_gold": "test_nyayafacts"}),
}


def log(*a):
    print(f"[{(time.time() - START) / 60:6.1f} min]", *a, flush=True)


def per_split_sample(df, k):
    """At most k rows per split (smoke runs only); keeps the split column on every pandas version."""
    return pd.concat([g.sample(min(len(g), k), random_state=SEED) for _, g in df.groupby("split")])


def seed_all(s=SEED):
    import torch
    random.seed(s); np.random.seed(s); torch.manual_seed(s); torch.cuda.manual_seed_all(s)


# ------------------------------------------------------------------ metrics
def metrics(y, p, thr=0.5):
    from sklearn.metrics import (accuracy_score, balanced_accuracy_score, brier_score_loss, f1_score,
                                 matthews_corrcoef, precision_recall_fscore_support, roc_auc_score)
    y, p = np.asarray(y).astype(int), np.asarray(p, dtype=float)
    pred = (p >= thr).astype(int)
    pr, rc, f1, _ = precision_recall_fscore_support(y, pred, average="macro", zero_division=0)
    per = precision_recall_fscore_support(y, pred, average=None, labels=[0, 1], zero_division=0)
    conf = np.maximum(p, 1 - p)
    bins = np.minimum((conf - 0.5) // 0.05, 9).astype(int)
    ece = sum(abs((pred[bins == b] == y[bins == b]).mean() - conf[bins == b].mean()) * (bins == b).mean()
              for b in range(10) if (bins == b).any())
    rng = np.random.default_rng(0)
    boots = []
    for _ in range(1000):
        i = rng.integers(0, len(y), len(y))
        boots.append(f1_score(y[i], pred[i], average="macro", zero_division=0))
    out = dict(n=int(len(y)), positive_share=round(float(y.mean()), 4), accuracy=accuracy_score(y, pred),
               balanced_accuracy=balanced_accuracy_score(y, pred), precision_macro=pr, recall_macro=rc, macro_f1=f1,
               macro_f1_ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
               recall_rejected=per[1][0], recall_accepted=per[1][1], mcc=matthews_corrcoef(y, pred),
               roc_auc=roc_auc_score(y, p) if len(set(y)) > 1 else None, brier=brier_score_loss(y, p), ece=ece)
    return {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in out.items()}


def mcnemar(correct_a, correct_b):
    from scipy.stats import binomtest
    a, b = np.asarray(correct_a, bool), np.asarray(correct_b, bool)
    n01, n10 = int((~a & b).sum()), int((a & ~b).sum())
    p = binomtest(n01, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0
    return {"b_right_a_wrong": n01, "a_right_b_wrong": n10, "p_value": round(float(p), 6)}


# ------------------------------------------------------------------ fine-tuning worker
def worker(name: str, gpu: int):
    import torch
    from transformers import AutoModel, AutoTokenizer, get_linear_schedule_with_warmup
    import exante_model as em

    seed_all()
    cfg = dict(CFG[name])
    if SMOKE:                                            # tiny CPU-friendly run: shorter documents, fewer rows
        cfg["max_chunks"] = min(cfg["max_chunks"], 2)
    dev_ = torch.device(f"cuda:{gpu}" if torch.cuda.is_available() else "cpu")
    df = pd.read_parquet(INP / cfg["data"])
    if SMOKE:
        df = per_split_sample(df, 12)
    tok = AutoTokenizer.from_pretrained(BASE)
    log(name, "tokenising", len(df), "rows on", dev_)
    df["chunks"] = [em.chunk_ids(tok, t, cfg["max_chunks"]) for t in df[cfg["text"]].fillna("")]
    df["n_chunks"] = df["chunks"].map(len)
    log(name, "chunks per doc:", df["n_chunks"].value_counts().sort_index().to_dict())

    tr = df[df["split"] == "train"].reset_index(drop=True)
    dv = df[df["split"] == cfg["dev"]].reset_index(drop=True)
    enc = AutoModel.from_pretrained(BASE, add_pooling_layer=False)
    model = em.ChunkClassifier(enc).to(dev_)
    head_params = [p for n, p in model.named_parameters() if not n.startswith("enc.")]
    enc_params = [p for n, p in model.named_parameters() if n.startswith("enc.")]
    opt = torch.optim.AdamW([{"params": enc_params, "lr": cfg["lr"]}, {"params": head_params, "lr": cfg["head_lr"]}],
                            weight_decay=0.01)
    epochs = 1 if SMOKE else cfg["epochs"]
    steps = math.ceil(len(tr) / (cfg["docs_per_step"] * cfg["accum"])) * epochs
    sched = get_linear_schedule_with_warmup(opt, int(0.06 * steps), steps)
    scaler = torch.amp.GradScaler("cuda", enabled=dev_.type == "cuda")
    pos = tr["label"].mean()
    weight = torch.tensor([0.5 / (1 - pos), 0.5 / pos], dtype=torch.float32, device=dev_)
    lossf = torch.nn.CrossEntropyLoss(weight=weight)
    ck = OUT / f"ckpt_{name}.pt"
    start_epoch, best, best_sd, hist = 0, -1.0, None, []
    if ck.exists():                                      # resume after an interrupted session
        s = torch.load(ck, map_location="cpu", weights_only=False)
        model.load_state_dict(s["model"]); opt.load_state_dict(s["opt"]); sched.load_state_dict(s["sched"])
        scaler.load_state_dict(s["scaler"]); start_epoch, best, hist = s["epoch"] + 1, s["best"], s["hist"]
        best_sd = s.get("best_sd")
        log(name, "resumed at epoch", start_epoch)

    def run_eval(frame, bs=8):
        model.eval()
        logits_all = []
        order = np.argsort(frame["n_chunks"].values)            # similar lengths together = less padding
        with torch.no_grad(), torch.autocast(dev_.type, dtype=torch.float16, enabled=dev_.type == "cuda"):
            for i in range(0, len(frame), bs):
                idx = order[i:i + bs]
                batch = em.collate(tok, [frame["chunks"].iloc[j] for j in idx], dev_)
                lg = model(*batch).float().cpu()
                logits_all.append((idx, lg))
        out = np.zeros((len(frame), 2), dtype=np.float32)
        for idx, lg in logits_all:
            out[idx] = lg.numpy()
        model.train()
        return out

    t_epoch = []
    for ep in range(start_epoch, epochs):
        t0 = time.time()
        model.train()
        perm = np.random.default_rng(SEED + ep).permutation(len(tr))
        n_steps = math.ceil(len(perm) / cfg["docs_per_step"])
        opt.zero_grad(set_to_none=True)
        for s in range(n_steps):
            idx = perm[s * cfg["docs_per_step"]:(s + 1) * cfg["docs_per_step"]]
            batch = em.collate(tok, [tr["chunks"].iloc[j] for j in idx], dev_)
            y = torch.tensor(tr["label"].values[idx], device=dev_)
            with torch.autocast(dev_.type, dtype=torch.float16, enabled=dev_.type == "cuda"):
                loss = lossf(model(*batch).float(), y) / cfg["accum"]
            scaler.scale(loss).backward()
            if (s + 1) % cfg["accum"] == 0 or s == n_steps - 1:
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt); scaler.update(); sched.step(); opt.zero_grad(set_to_none=True)
            if s % 200 == 0:
                el = time.time() - t0
                eta = el / max(s, 1) * (n_steps - s) / 60
                log(f"{name} ep{ep} step {s}/{n_steps} loss {loss.item() * cfg['accum']:.4f} epoch-eta {eta:.1f} min")
        lg = run_eval(dv)
        p = torch.softmax(torch.tensor(lg), -1)[:, 1].numpy()
        m = metrics(dv["label"].values, p)
        t_epoch.append(time.time() - t0)
        hist.append({"epoch": ep, "dev_macro_f1": m["macro_f1"], "dev_accuracy": m["accuracy"], "minutes": round(t_epoch[-1] / 60, 1)})
        log(name, "epoch", ep, "dev", hist[-1])
        if m["macro_f1"] > best:
            best = m["macro_f1"]
            best_sd = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                    "scaler": scaler.state_dict(), "epoch": ep, "best": best, "hist": hist, "best_sd": best_sd}, ck)
        elapsed_h = (time.time() - START) / 3600
        if elapsed_h + np.mean(t_epoch) / 3600 > SOFT_DEADLINE_H:
            log(name, "soft deadline reached; stopping after epoch", ep)
            break

    # best epoch -> fp16 round trip (exactly what the Space loads) -> calibrate on dev -> test
    model.load_state_dict(best_sd)
    out_dir = OUT / "models" / name
    em.save(model, tok, out_dir, {"name": name, "base": BASE, "max_chunks": cfg["max_chunks"]})
    model, tok, _ = em.load(out_dir, dev_)
    lg_dev = run_eval(dv)
    T = fit_temperature(lg_dev, dv["label"].values)
    p_dev = torch.softmax(torch.tensor(lg_dev) / T, -1)[:, 1].numpy()
    conf = np.maximum(p_dev, 1 - p_dev)
    thr = float(np.quantile(conf, 0.20))                 # the 20% least confident dev cases become "too close to call"
    answered = conf >= thr
    sel_acc = float(((p_dev >= 0.5).astype(int) == dv["label"].values)[answered].mean())
    meta = {"name": name, "base": BASE, "max_chunks": cfg["max_chunks"], "temperature": round(float(T), 4),
            "abstain_below": round(thr, 4), "dev_selective_accuracy_at_80pct": round(sel_acc, 4),
            "dev_metrics": metrics(dv["label"].values, p_dev), "history": hist,
            "train_rows": len(tr), "dev_rows": len(dv), "train_minutes": round(sum(t_epoch) / 60, 1),
            "best_dev_macro_f1": best}
    (out_dir / "exante.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    preds = []
    tests = dict(cfg["tests"])
    for tname, split in tests.items():
        fr = df[df["split"] == split].reset_index(drop=True)
        if fr.empty:
            continue
        p = torch.softmax(torch.tensor(run_eval(fr)) / T, -1)[:, 1].numpy()
        preds.append(pd.DataFrame({"test_set": tname, "case_id": fr.get("case_id", fr.get("fid")), "true_label": fr["label"].values,
                                   "prob_accepted": p.round(4)}))
    if name == "full":                                   # cross-check: the full model reading facts (what v1 did with descriptions)
        fx = pd.read_parquet(INP / "facts_cases.parquet")
        fx = fx[fx["split"].isin(["test_firac", "test_nyayafacts"])].reset_index(drop=True)
        if SMOKE:
            fx = fx.sample(min(len(fx), 12), random_state=SEED).reset_index(drop=True)
        fx["chunks"] = [em.chunk_ids(tok, t, cfg["max_chunks"]) for t in fx["text"]]
        fx["n_chunks"] = fx["chunks"].map(len)
        p = torch.softmax(torch.tensor(run_eval(fx)) / T, -1)[:, 1].numpy()
        preds.append(pd.DataFrame({"test_set": fx["split"].map({"test_firac": "firac_2024", "test_nyayafacts": "nyayafacts_gold"}),
                                   "case_id": fx["fid"], "true_label": fx["label"].values, "prob_accepted": p.round(4)}))
    pd.concat(preds).assign(model=f"v2 {name}").to_csv(OUT / "eval" / f"pred_v2_{name}.csv", index=False)
    if ck.exists():
        ck.unlink()
    log(name, "done; best dev macro-F1", best, "T", T, "abstain below", thr)


def fit_temperature(logits, y):
    import torch
    lg, yy = torch.tensor(logits, dtype=torch.float32), torch.tensor(y, dtype=torch.long)
    t = torch.ones(1, requires_grad=True)
    opt = torch.optim.LBFGS([t], lr=0.05, max_iter=200)

    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.cross_entropy(lg / t.clamp(min=0.05), yy)
        loss.backward()
        return loss
    opt.step(closure)
    return float(t.clamp(min=0.05).item())


# ------------------------------------------------------------------ CPU baselines
def baselines():
    import joblib
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import f1_score
    from sklearn.pipeline import Pipeline
    rows, info = [], {}
    for name, cfg in CFG.items():
        df = pd.read_parquet(INP / cfg["data"])
        text = df[cfg["text"]].fillna("")
        if name == "full":
            text = text.str[-20000:]                       # the end of the judgment carries most of the signal
        df["t"] = text
        if SMOKE:
            df = per_split_sample(df, 200)
        tr, dv = df[df.split == "train"], df[df.split == "dev"]
        best = None
        for C in [0.5, 1, 2, 4]:
            pipe = Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=200000, sublinear_tf=True,
                                                       stop_words="english")),
                             ("clf", LogisticRegression(C=C, max_iter=2000, class_weight="balanced"))])
            pipe.fit(tr["t"], tr["label"])
            f = f1_score(dv["label"], pipe.predict(dv["t"]), average="macro")
            if best is None or f > best[0]:
                best = (f, C, pipe)
        f, C, pipe = best
        (OUT / "baselines").mkdir(parents=True, exist_ok=True)
        joblib.dump(pipe, OUT / "baselines" / f"tfidf_lr_{name}.joblib", compress=3)
        info[name] = {"C": C, "dev_macro_f1": round(float(f), 4)}
        maj = int(tr["label"].mean() >= 0.5)
        for tname, split in cfg["tests"].items():
            te = df[df.split == split]
            ids = te["case_id"] if "case_id" in te else te["fid"]
            rows.append(pd.DataFrame({"test_set": tname, "case_id": ids.values, "true_label": te["label"].values,
                                      "prob_accepted": pipe.predict_proba(te["t"])[:, 1].round(4), "model": f"TF-IDF + LogReg ({name})"}))
            rows.append(pd.DataFrame({"test_set": tname, "case_id": ids.values, "true_label": te["label"].values,
                                      "prob_accepted": float(maj), "model": "Majority class"}))
        log("baseline", name, info[name])
    pd.concat(rows).to_csv(OUT / "eval" / "pred_baselines.csv", index=False)
    return info


# ------------------------------------------------------------------ v1 on facts (what the deployed v1 did with descriptions)
def v1_on_facts():
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    d = Path(snapshot_download(V1_SPACE, repo_type="space", allow_patterns=["final/inlegalbert/*"])) / "final" / "inlegalbert"
    cfg = json.load(open(d / "temperature.json"))
    tok = AutoTokenizer.from_pretrained(d, truncation_side="left")
    dv = "cuda" if torch.cuda.is_available() else "cpu"
    m = AutoModelForSequenceClassification.from_pretrained(d).to(dv).eval()
    if dv == "cuda":
        m = m.half()
    fx = pd.read_parquet(INP / "facts_cases.parquet")
    fx = fx[fx["split"].isin(["test_firac", "test_nyayafacts"])].reset_index(drop=True)
    if SMOKE:
        fx = fx.sample(min(len(fx), 12), random_state=SEED).reset_index(drop=True)
    probs = []
    with torch.no_grad():
        for i in range(0, len(fx), 32):
            t = [s[-cfg["max_chars"]:] for s in fx["text"].iloc[i:i + 32]]
            x = tok(t, truncation=True, max_length=512, padding=True, return_tensors="pt").to(dv)
            probs.append(torch.softmax(m(**x).logits.float() / cfg["temperature"], -1)[:, 1].cpu().numpy())
    p = np.concatenate(probs)
    pd.DataFrame({"test_set": fx["split"].map({"test_firac": "firac_2024", "test_nyayafacts": "nyayafacts_gold"}),
                  "case_id": fx["fid"], "true_label": fx["label"], "prob_accepted": p.round(4),
                  "model": "v1 InLegalBERT last-512 (deployed)"}).to_csv(OUT / "eval" / "pred_v1_on_facts.csv", index=False)
    del m
    if dv == "cuda":
        torch.cuda.empty_cache()


# ------------------------------------------------------------------ search index
def build_index():
    import joblib
    import scipy.sparse as sp
    import torch
    from huggingface_hub import snapshot_download
    from sklearn.feature_extraction.text import CountVectorizer
    from transformers import AutoModel, AutoTokenizer
    corpus = pd.read_parquet(INP / "corpus.parquet")
    if SMOKE:
        corpus = corpus.head(300)
    texts = corpus["index_text"].fillna("").str[:3000].tolist()
    d = OUT / "models" / "bge-small"
    snapshot_download(EMB, local_dir=d, allow_patterns=["config.json", "model.safetensors", "tokenizer*", "vocab.txt",
                                                        "special_tokens_map.json"])
    tok = AutoTokenizer.from_pretrained(d)
    dv = "cuda" if torch.cuda.is_available() else "cpu"
    m = AutoModel.from_pretrained(d).to(dv).eval()
    if dv == "cuda":
        m = m.half()
    embs = []
    with torch.no_grad():
        for i in range(0, len(texts), 128):
            x = tok(texts[i:i + 128], truncation=True, max_length=512, padding=True, return_tensors="pt").to(dv)
            h = m(**x).last_hidden_state[:, 0].float()
            embs.append(torch.nn.functional.normalize(h, dim=-1).cpu().numpy())
    E = np.concatenate(embs).astype(np.float16)
    (OUT / "index").mkdir(parents=True, exist_ok=True)
    np.save(OUT / "index" / "embeddings.npy", E)
    cv = CountVectorizer(stop_words="english", min_df=2, max_df=0.5, max_features=300000, dtype=np.float32)
    tf = cv.fit_transform([" ".join(t.split()[:1000]) for t in texts]).tocsr()
    N, dl = tf.shape[0], np.asarray(tf.sum(1)).ravel()
    df_ = np.bincount(tf.indices, minlength=tf.shape[1])
    idf = np.log(1 + (N - df_ + 0.5) / (df_ + 0.5)).astype(np.float32)
    k1, b = 1.5, 0.75
    rows = np.repeat(np.arange(N), np.diff(tf.indptr))
    tfv = tf.data
    w = idf[tf.indices] * tfv * (k1 + 1) / (tfv + k1 * (1 - b + b * dl[rows] / dl.mean()))
    W = sp.csr_matrix((w.astype(np.float32), tf.indices, tf.indptr), shape=tf.shape)
    sp.save_npz(OUT / "index" / "bm25_W.npz", W)
    joblib.dump(cv, OUT / "index" / "bm25_vectorizer.joblib", compress=3)
    log("index", E.shape, W.shape)
    return {"embedding_model": EMB, "cases": int(N), "dim": int(E.shape[1]), "bm25_vocab": int(W.shape[1])}


# ------------------------------------------------------------------ summary
TEST_LABELS = {"predex_test": "PredEx test, full judgment (v1 split, 2,795 cases)",
               "predex_test_clean": "PredEx test without the cases v1 saw a copy of in training (clean subset)",
               "firac_2024": "FIRAC-APPEALS facts, decided Jul 2024 to 2026 (temporal, silver labels)",
               "nyayafacts_gold": "NyayaFacts expert facts of PredEx test cases (gold labels)"}


def summarise(base_info, index_info):
    ev = OUT / "eval"
    frames = [pd.read_csv(f) for f in ev.glob("pred_*.csv")]
    v1 = pd.read_csv(inp("v1/predictions.csv"))
    v1 = v1.rename(columns={"model": "model"}).assign(test_set="predex_test")[["test_set", "case_id", "true_label", "prob_accepted", "model"]]
    v1["model"] = v1["model"].replace({"InLegalBERT (fine-tuned)": "v1 InLegalBERT last-512 (deployed)"}).map(
        lambda s: s if s.startswith("v1") else f"v1 {s}")
    allp = pd.concat(frames + [v1], ignore_index=True)
    # clean PredEx subset: test cases with no copy (text, opening, ending or name) in v1's training split
    contaminated = set(json.loads((INP / "audit.json").read_text())["predex"].get("test_case_ids_with_a_copy_in_v1_train", []))
    clean = allp[(allp.test_set == "predex_test") & ~allp.case_id.isin(contaminated)].assign(test_set="predex_test_clean")
    allp = pd.concat([allp, clean], ignore_index=True)
    allp["pred_label"] = (allp["prob_accepted"] >= 0.5).astype(int)
    allp["is_correct"] = (allp["pred_label"] == allp["true_label"]).astype(int)
    allp.to_csv(ev / "predictions_all.csv", index=False)
    res = {}
    for (ts, mname), g in allp.groupby(["test_set", "model"]):
        res.setdefault(ts, {"label": TEST_LABELS.get(ts, ts), "models": {}})["models"][mname] = metrics(g["true_label"], g["prob_accepted"])
    comp = {}
    for ts in ("predex_test", "predex_test_clean"):
        a = allp[(allp.test_set == ts) & (allp.model == "v1 InLegalBERT last-512 (deployed)")].set_index("case_id")
        b_ = allp[(allp.test_set == ts) & (allp.model == "v2 full")].set_index("case_id")
        common = a.index.intersection(b_.index)
        if len(common):
            comp[f"v2_full_vs_v1_on_{ts}"] = {"cases": int(len(common)),
                                              **mcnemar(a.loc[common, "is_correct"], b_.loc[common, "is_correct"])}
    b = allp[(allp.test_set == "predex_test") & (allp.model == "v2 full")].set_index("case_id")
    # leakage gap on the same cases: full judgment (v2 full) vs expert facts only (v2 facts)
    g = allp[(allp.test_set == "nyayafacts_gold") & (allp.model == "v2 facts")].set_index("case_id")
    common = b.index.intersection(g.index)
    if len(common):
        comp["leakage_gap_same_cases"] = {"cases": int(len(common)),
                                          "full_judgment": metrics(b.loc[common, "true_label"], b.loc[common, "prob_accepted"]),
                                          "facts_only": metrics(g.loc[common, "true_label"], g.loc[common, "prob_accepted"])}
    train = {n: json.loads((OUT / "models" / n / "exante.json").read_text()) for n in CFG if (OUT / "models" / n / "exante.json").exists()}
    import sklearn, torch, transformers
    summary = {"generated_utc": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), "smoke_run": SMOKE, "tests": res,
               "comparisons": comp, "training": train, "baselines": base_info, "index": index_info,
               "env": {"torch": torch.__version__, "transformers": transformers.__version__, "sklearn": sklearn.__version__,
                       "numpy": np.__version__, "pandas": pd.__version__, "python": sys.version.split()[0],
                       "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"},
               "total_minutes": round((time.time() - START) / 60, 1),
               "data_audit": json.loads((INP / "audit.json").read_text())}
    (ev / "metrics.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    log("summary written")
    for ts, r in res.items():
        for mname, m in r["models"].items():
            log(f"{ts:16s} {mname:42s} acc {m['accuracy']:.4f} mF1 {m['macro_f1']:.4f} auc {m['roc_auc']}")
    log(json.dumps(comp, default=str)[:2000])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", choices=list(CFG))
    ap.add_argument("--gpu", type=int, default=0)
    a = ap.parse_args()
    (OUT / "eval").mkdir(parents=True, exist_ok=True)
    if a.train:
        worker(a.train, a.gpu)
        return
    import torch
    log("input", INP, "gpus", torch.cuda.device_count(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    for f in ["corpus.parquet", "case_statutes.csv", "case_acts.csv", "audit.json"]:
        shutil.copy(INP / f, OUT / "data" / f)
    (OUT / "data" / "v1").mkdir(exist_ok=True)
    for f in ["predictions.csv", "model_runs.csv", "metrics_by_group.csv", "final_info.json"]:
        shutil.copy(inp(f"v1/{f}"), OUT / "data" / "v1" / f)
    n_gpu = max(1, torch.cuda.device_count())
    procs = []
    for i, name in enumerate(CFG):
        logf = open(OUT / "eval" / f"train_{name}.log", "w")
        procs.append((name, subprocess.Popen([sys.executable, __file__, "--train", name, "--gpu", str(i % n_gpu)],
                                             stdout=logf, stderr=subprocess.STDOUT), logf))
        if n_gpu == 1:                                   # one GPU: run the two trainings one after the other
            if procs[-1][1].wait() != 0:
                raise SystemExit(f"worker {name} failed: " + (OUT / "eval" / f"train_{name}.log").read_text()[-2000:])
    base_info = baselines()
    for name, p, logf in procs:
        rc = p.wait()
        logf.close()
        tail = (OUT / "eval" / f"train_{name}.log").read_text()[-3000:]
        log(f"worker {name} exit {rc}\n{tail}")
        if rc != 0:
            raise SystemExit(f"worker {name} failed")
    v1_on_facts()
    index_info = build_index()
    summarise(base_info, index_info)
    log("ALL DONE")


if __name__ == "__main__":
    main()
