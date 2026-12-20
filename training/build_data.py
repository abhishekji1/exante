"""Build the prepared ExAnte v2 dataset on the local CPU.

Inputs (downloaded once into data/raw/, all public and ungated):
  * PredEx            L-NLProc/PredEx                                              Apache-2.0
  * NyayaFacts        L-NLProc/TathyaNyaya-and-FactLegalLlama-NyayaFacts-Datasets  Apache-2.0
  * FIRAC-APPEALS     mborcin/firac-appeals (supreme_court config)                 CC-BY-4.0
  * v1 artifacts      abhishek-1-gglacc/exante Space, final/ (split, metadata, v1 predictions)

Output: prepared/ (uploaded to Kaggle as a private dataset and read by train_kaggle.py)
  full_cases.parquet   PredEx cases with the v1 case IDs and split, full text, gold facts where known
  facts_cases.parquet  facts-only rows (train / dev / test_firac / test_nyayafacts)
  corpus.parquet       every case for the dashboard and similar-case search (no full text)
  case_statutes.csv, case_acts.csv   laws cited per corpus case
  v1/                  v1 predictions and metrics, for the comparison in the Metrics & Status tab
  audit.json           counts, overlap checks and file hashes (acceptance criterion A3)

Run:  python training/build_data.py
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "prepared"
SPACE = "abhishek-1-gglacc/exante"
FIRAC_DEV_FROM = "2022-01-01"          # FIRAC train rows decided on or after this date become validation rows


# ---------------------------------------------------------------- helpers
def fetch(repo: str, path: str, repo_type: str = "dataset") -> Path:
    return Path(hf_hub_download(repo, path, repo_type=repo_type, local_dir=str(RAW / repo.replace("/", "__"))))


def clean(t) -> str:
    return re.sub(r"\s+", " ", html.unescape(str(t))).strip() if isinstance(t, str) else ""


def norm_name(s) -> str:
    s = html.unescape(str(s)).lower()
    s = re.sub(r"\bversus\b|\bvs\b\.?|\bv\b\.?", " vs ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(s.split())


def norm_text(t) -> str:
    """Letters and digits only: copies that differ in spacing or punctuation become identical."""
    return re.sub(r"[^a-z0-9]", "", html.unescape(str(t)).lower()) if isinstance(t, str) else ""


def text_hash(t: str) -> str:
    return hashlib.sha1(norm_text(t).encode("utf-8")).hexdigest()


def near_keys(t: str) -> tuple[str, str]:
    """Keys for near-duplicates: the first and the last 400 normalised characters."""
    n = norm_text(t)
    return (n[:400], n[-400:]) if len(n) >= 800 else (n, n)


def np_list(s) -> list[str]:
    """FIRAC stores lists as numpy reprs: "['a'\\n 'b']". Return the items as strings."""
    if not isinstance(s, str):
        return [] if s is None else [str(x) for x in s]
    s = s.strip()
    if not s.startswith("["):
        return [s] if s else []
    body = s[1:-1].strip()
    if not body:
        return []
    parts = re.split(r"['\"]\s*\n\s*['\"]", body)
    return [p.strip().strip("'\"").strip() for p in parts if p.strip().strip("'\"").strip()]


def decade_label(y) -> str:
    return "Unknown" if pd.isna(y) else f"{int(y) // 10 * 10}s"


def length_band(w) -> str:
    if w < 1000:
        return "1. Under 1,000 words"
    if w < 3000:
        return "2. 1,000 to 3,000"
    if w < 6000:
        return "3. 3,000 to 6,000"
    if w < 10000:
        return "4. 6,000 to 10,000"
    return "5. Over 10,000 words"


# ---------------------------------------------------------------- laws (FIRAC rules -> v1 style "Section 302, Indian Penal Code")
ACT_ALIASES = {
    "ipc": "Indian Penal Code", "indian penal code": "Indian Penal Code", "penal code": "Indian Penal Code",
    "crpc": "Code of Criminal Procedure", "code of criminal procedure": "Code of Criminal Procedure",
    "criminal procedure code": "Code of Criminal Procedure",
    "cpc": "Code of Civil Procedure", "code of civil procedure": "Code of Civil Procedure", "civil procedure code": "Code of Civil Procedure",
    "constitution": "Constitution of India", "constitution of india": "Constitution of India", "the constitution": "Constitution of India",
    "indian constitution": "Constitution of India",
    "evidence act": "Indian Evidence Act", "indian evidence act": "Indian Evidence Act",
    "income tax act": "Income Tax Act", "income-tax act": "Income Tax Act",
    "ndps act": "Narcotic Drugs and Psychotropic Substances Act",
    "bharatiya nyaya sanhita": "Bharatiya Nyaya Sanhita", "bns": "Bharatiya Nyaya Sanhita",
    "bharatiya nagarik suraksha sanhita": "Bharatiya Nagarik Suraksha Sanhita", "bnss": "Bharatiya Nagarik Suraksha Sanhita",
    "negotiable instruments act": "Negotiable Instruments Act", "ni act": "Negotiable Instruments Act",
    "motor vehicles act": "Motor Vehicles Act", "mv act": "Motor Vehicles Act",
    "land acquisition act": "Land Acquisition Act", "arbitration act": "Arbitration and Conciliation Act",
    "arbitration and conciliation act": "Arbitration and Conciliation Act", "companies act": "Companies Act",
    "industrial disputes act": "Industrial Disputes Act", "transfer of property act": "Transfer of Property Act",
    "limitation act": "Limitation Act", "specific relief act": "Specific Relief Act", "contract act": "Indian Contract Act",
    "indian contract act": "Indian Contract Act", "central excise act": "Central Excise Act", "customs act": "Customs Act",
    "prevention of corruption act": "Prevention of Corruption Act", "hindu marriage act": "Hindu Marriage Act",
    "hindu succession act": "Hindu Succession Act", "representation of the people act": "Representation of the People Act",
}
GENERIC_ACT = re.compile(r"^(relevant|the|said|concerned|applicable|state|central|unknown|not specified|n/?a)\b.*(act|rules?|statute)?$", re.I)


def norm_act(ref: str) -> str | None:
    r = html.unescape(ref or "").strip().strip(".")
    r = re.sub(r",?\s*\(?\b(1[89]\d\d|20[0-2]\d)\b\)?", "", r)          # drop the year: "Indian Penal Code, 1860"
    r = re.sub(r"^the\s+", "", r, flags=re.I).strip(" ,;")
    if not r or len(r) < 3 or GENERIC_ACT.match(r) or len(r) > 90:
        return None
    key = r.lower()
    if key in ACT_ALIASES:
        return ACT_ALIASES[key]
    for k, v in ACT_ALIASES.items():                                     # "Constitution of India (Article 14)" etc.
        if key.startswith(k + " ") and len(k) > 6:
            return v
    if not re.search(r"\b(act|code|constitution|rules?|regulations?|order|ordinance|sanhita|adhiniyam)\b", key):
        return None
    if re.search(r"\b(sales tax|vat|value added tax)\b", key):
        return "Sales Tax Acts"
    if re.search(r"\brent\b", key):
        return "Rent Control Acts"
    return " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in r.split())


PROV = re.compile(r"\b(Section|Sections|Article|Articles|Order|Rule|Rules|Regulation)s?\.?\s+([0-9]+[A-Z]{0,2})", re.I)
RULE_RE = re.compile(r"'type': '(statute|constitutional_provision)', 'reference': (['\"])(.*?)\2, 'provision': (['\"])(.*?)\4", re.S)


def firac_laws(rules) -> list[tuple[str, str]]:
    out = []
    for kind, _, ref, _, prov in RULE_RE.findall(str(rules)):
        act = "Constitution of India" if kind == "constitutional_provision" and not norm_act(ref) else norm_act(ref)
        if not act:
            continue
        for word, num in PROV.findall(prov or ""):
            w = word.lower().rstrip("s")
            label = "Article" if w == "article" or act == "Constitution of India" else w.capitalize()
            if label == "Article" and act == "Constitution of India" and int(re.match(r"\d+", num).group()) > 395:
                continue                                 # the Constitution has 395 Articles; higher numbers are mislabelled sections
            out.append((act, f"{label} {num.upper()}"))
        if not PROV.search(prov or ""):
            out.append((act, ""))
    return list(dict.fromkeys(out))


# ---------------------------------------------------------------- case type (v1 categories) from the Acts cited
TYPE_RULES = [
    ("Criminal", r"Penal Code|Criminal Procedure|Evidence Act|Narcotic|Prevention of Corruption|Arms Act|Nyaya Sanhita|Nagarik Suraksha|Dowry|POCSO|Protection of Children|Terrorist|Unlawful Activities"),
    ("Tax", r"Income Tax|Sales Tax|Excise|Customs|Goods and Services|GST|Wealth Tax|Gift Tax|Finance Act|Stamp Act|Service Tax|Entry Tax"),
    ("Service", r"Industrial Disputes|Service|Pension|Employees|Payment of Gratuity|Workmen|Labour|Factories|Minimum Wages|Recruitment|Civil Services|Fundamental Rules"),
    ("Land and Property", r"Land Acquisition|Transfer of Property|Rent Control|Tenancy|Land Reforms|Ceiling|Registration Act|Easements|Urban Land|Specific Relief"),
    ("Constitutional / Writ", r"Constitution of India"),
    ("Civil", r"Civil Procedure|Contract|Arbitration|Companies|Limitation|Negotiable|Motor Vehicles|Consumer Protection|Hindu|Succession|Partnership|Sale of Goods|Insolvency|Banking|Electricity|Trade Marks|Patents|Copyright"),
]


def case_type(acts: list[str]) -> str:
    joined = " | ".join(acts)
    for name, pat in TYPE_RULES:
        if name == "Constitutional / Writ":
            continue
        if re.search(pat, joined, re.I):
            return name
    return "Constitutional / Writ" if "Constitution of India" in acts else "Other"


# ---------------------------------------------------------------- build
def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "v1").mkdir(exist_ok=True)
    audit: dict = {"built_with": {"pandas": pd.__version__, "numpy": np.__version__, "python": sys.version.split()[0]}}

    # v1 artifacts from the live Space (split and metadata are the reference for comparison)
    v1 = {f: fetch(SPACE, f"final/{f}", "space") for f in [
        "data/cases.csv", "index/cases_lookup.parquet", "data/case_statutes.csv", "data/case_acts.csv",
        "predictions.csv", "model_runs.csv", "metrics_by_group.csv", "final_info.json"]}
    for f in ["predictions.csv", "model_runs.csv", "metrics_by_group.csv", "final_info.json"]:
        shutil.copy(v1[f], OUT / "v1" / Path(f).name)
    cases = pd.read_csv(v1["data/cases.csv"])
    lookup = pd.read_parquet(v1["index/cases_lookup.parquet"])
    v1_stat = pd.read_csv(v1["data/case_statutes.csv"])
    v1_acts = pd.read_csv(v1["data/case_acts.csv"])

    # ---- 1. PredEx full judgments, mapped back to the v1 case IDs through the 1,500-character snippet
    pe = pd.concat([pd.read_csv(fetch("L-NLProc/PredEx", "train.csv")), pd.read_csv(fetch("L-NLProc/PredEx", "test.csv"))],
                   ignore_index=True)
    pe["text"] = pe["Input"].map(clean)
    cand: dict[str, list[tuple[str, str]]] = {}
    for cid, snip in zip(lookup["case_id"], lookup["snippet"].map(clean)):
        cand.setdefault(snip[:300], []).append((cid, snip))
    taken, ids = set(), []
    for t in pe["text"]:
        best = None
        for cid, snip in cand.get(t[:300], []):        # the v1 snippet is the start of the cleaned PredEx text
            if cid in taken:
                continue
            n = len(os.path.commonprefix([snip, t[:len(snip)]]))
            if best is None or n > best[1]:
                best = (cid, n)
        if best and best[1] >= 290:
            taken.add(best[0])
            ids.append(best[0])
        else:
            ids.append(None)
    pe["case_id"] = ids
    pe = pe.dropna(subset=["case_id"])
    full = cases.merge(pe[["case_id", "text", "Label"]], on="case_id", how="left")
    audit["predex"] = {"v1_cases": len(cases), "matched_text": int(full["text"].notna().sum()),
                       "label_mismatch": int((full["Label"].notna() & (full["Label"] != full["label"])).sum())}
    full = full[(full["Label"] == full["label"]) | full["Label"].isna()].drop(columns="Label")
    full["name_n"] = full["case_name"].map(norm_name)
    full["h"] = full["text"].map(lambda t: text_hash(t) if isinstance(t, str) else None)
    keys = full["text"].map(lambda t: near_keys(t) if isinstance(t, str) else (None, None))
    full["head"], full["tail"] = keys.str[0], keys.str[1]
    held = full[full.split.isin(["dev", "test"])]
    test = full[full.split == "test"]

    def matches(frame, ref):        # same text (normalised), same opening, same ending, or same case name
        return (frame["h"].isin(set(ref["h"].dropna())) | frame["head"].isin(set(ref["head"].dropna()))
                | frame["tail"].isin(set(ref["tail"].dropna())) | frame["name_n"].isin(set(ref["name_n"])))
    tr = full["split"] == "train"
    dup = tr & matches(full, held)
    # test cases that v1 saw in training (a copy of them was in v1's train split): reported as a separate, clean subset
    tr_rows = full[tr]
    contaminated = sorted(test.loc[matches(test, tr_rows), "case_id"])
    audit["predex"]["v1_train_rows_duplicating_dev_or_test_removed"] = int(dup.sum())   # v1 trained on these
    audit["predex"]["test_cases_with_a_copy_in_v1_train"] = len(contaminated)
    audit["predex"]["test_case_ids_with_a_copy_in_v1_train"] = contaminated
    full.loc[dup, "split"] = "train_removed_duplicate"

    # ---- 2. NyayaFacts: expert facts. Union of the released files, one row per case name; names that are ambiguous are dropped
    nf = pd.concat([pd.read_csv(fetch("L-NLProc/TathyaNyaya-and-FactLegalLlama-NyayaFacts-Datasets", f"{f}.csv")).assign(file=f)
                    for f in ["train_single", "train_multi", "dev", "test"]], ignore_index=True)
    nf["name_n"] = nf["Case Name"].map(norm_name)
    nf["facts"] = nf["text"].map(clean)
    nf = nf[nf["facts"].str.split().str.len() >= 40]
    nf = nf.drop_duplicates("name_n", keep="first")
    ambiguous = set(full.loc[full["name_n"].duplicated(keep=False), "name_n"])
    gold = nf[~nf["name_n"].isin(ambiguous)].set_index("name_n")["facts"]
    full["facts_gold"] = full["name_n"].map(gold)
    audit["nyayafacts"] = {"rows_released": int(sum(len(pd.read_csv(fetch("L-NLProc/TathyaNyaya-and-FactLegalLlama-NyayaFacts-Datasets", f"{f}.csv")))
                                                     for f in ["train_single", "train_multi", "dev", "test"])),
                           "unique_cases": len(nf), "attached_to_predex": int(full["facts_gold"].notna().sum()),
                           "note": "train_multi.csv contains every dev and test row; only the PredEx split is used to assign rows"}

    # ---- 3. FIRAC-APPEALS supreme_court
    fr = pd.concat([pd.read_parquet(fetch("mborcin/firac-appeals", f"data/supreme_court/{s}.parquet")).assign(fsplit=s)
                    for s in ["train", "test"]], ignore_index=True)
    meta = fr["metadata"]
    fr["case_name"] = meta.map(lambda m: clean(m.get("title") or "")).str.replace(" versus ", " Vs. ", case=False)
    fr["date"] = meta.map(lambda m: m.get("decision_date"))
    fr["year"] = pd.to_datetime(fr["date"], errors="coerce").dt.year
    fr["facts"] = fr["firac"].map(lambda f: clean(" ".join(np_list(f.get("facts")))))
    fr["issues"] = fr["firac"].map(lambda f: clean(" ".join(np_list(f.get("issues")))))
    fr["laws"] = fr["firac"].map(lambda f: firac_laws(f.get("rules")))
    fr["label"] = fr["simplified_outcome_label"].map({"allowed": 1, "dismissed": 0})
    fr["name_n"] = fr["case_name"].map(norm_name)
    fr["word_count"] = fr["judgment_text"].map(lambda t: len(str(t).split()))
    fr = fr[fr["facts"].str.split().str.len() >= 30].reset_index(drop=True)
    fr["case_id"] = [f"FX{i:05d}" for i in range(len(fr))]

    # ---- 4. facts-only rows and splits
    eval_names = set(full.loc[full["split"].isin(["dev", "test"]), "name_n"])
    firac_test_names = set(fr.loc[fr["fsplit"] == "test", "name_n"])
    cross = (full["split"] == "train") & full["name_n"].isin(firac_test_names)
    audit["predex"]["train_rows_in_firac_test_removed"] = int(cross.sum())
    full.loc[cross, "split"] = "train_removed_duplicate"
    fb = fr[fr["label"].notna()].copy()
    fb["split"] = np.where(fb["fsplit"] == "test", "test_firac", np.where(fb["date"] >= FIRAC_DEV_FROM, "dev", "train"))
    before = int((fb["split"] == "train").sum())
    fb = fb[~((fb["split"] == "train") & fb["name_n"].isin(eval_names))]
    audit["firac"] = {"rows": len(fr), "binary_rows": int(fr["label"].notna().sum()), "other_dropped": int(fr["label"].isna().sum()),
                      "train_rows_removed_overlap_predex_eval": before - int((fb["split"] == "train").sum()),
                      "label_counts_by_split": {s: g["label"].value_counts().to_dict() for s, g in fb.groupby("split")}}
    f_rows = [fb.assign(source="FIRAC", fid=fb["case_id"], text=fb["facts"])[
        ["fid", "source", "split", "label", "text", "year", "case_name", "name_n"]]]
    g = full[full["facts_gold"].notna()]
    g = g[g["split"].isin(["train", "dev", "test"])]
    nf_split = g["split"].map({"train": "train", "dev": "dev", "test": "test_nyayafacts"})
    f_rows.append(pd.DataFrame({"fid": g["case_id"], "source": "NyayaFacts", "split": nf_split, "label": g["label"],
                                "text": g["facts_gold"], "year": g["year"], "case_name": g["case_name"], "name_n": g["name_n"]}))
    facts = pd.concat(f_rows, ignore_index=True)
    held = set(facts.loc[facts["split"] != "train", "name_n"]) | firac_test_names
    facts = facts[~((facts["split"] == "train") & facts["name_n"].isin(held))]
    facts["h"] = facts["text"].map(text_hash)
    fk = facts["text"].map(near_keys)
    facts["head"], facts["tail"] = fk.str[0], fk.str[1]
    ev = facts[facts["split"] != "train"]
    near = facts["h"].isin(set(ev["h"])) | facts["head"].isin(set(ev["head"])) | facts["tail"].isin(set(ev["tail"]))
    facts = facts[~((facts["split"] == "train") & near)].drop_duplicates("h")
    facts["label"] = facts["label"].astype(int)
    tr_names = set(facts.loc[facts.split == "train", "name_n"])
    tr_h = set(facts.loc[facts.split == "train", "h"]) | set(facts.loc[facts.split == "train", "head"]) | set(facts.loc[facts.split == "train", "tail"])
    audit["facts"] = {"rows_by_split": facts["split"].value_counts().to_dict(),
                      "rows_by_source_split": facts.groupby(["source", "split"]).size().rename(lambda x: x).to_dict(),
                      "positive_share_by_split": facts.groupby("split")["label"].mean().round(4).to_dict(),
                      "leak_check_train_vs_eval_names": int(facts.loc[facts.split != "train", "name_n"].isin(tr_names).sum()),
                      "leak_check_train_vs_eval_text": int((facts.loc[facts.split != "train", "h"].isin(tr_h)
                                                            | facts.loc[facts.split != "train", "head"].isin(tr_h)
                                                            | facts.loc[facts.split != "train", "tail"].isin(tr_h)).sum())}
    audit["facts"]["rows_by_source_split"] = {f"{a}/{b}": int(v) for (a, b), v in
                                             facts.groupby(["source", "split"]).size().items()}
    # full-judgment leak check (v1 split; dedup by v1)
    ft = full[full["text"].notna()]
    ftr, fte = ft[ft.split == "train"], ft[ft.split.isin(["dev", "test"])]
    audit["predex"]["leak_check_test_text_in_train"] = int(matches(fte, ftr).sum())   # dev + test vs train, all keys
    audit["predex"]["leak_check_firac_test_names_in_train"] = int(ftr["name_n"].isin(firac_test_names).sum())
    audit["predex"]["rows_with_text_by_split"] = ft["split"].value_counts().to_dict()

    # ---- 5. corpus for the dashboard and the similar-case search
    lk = lookup.set_index("case_id")
    pc = full.copy()
    pc["source"] = "PredEx"
    pc["date"] = None
    pc["snippet"] = pc["case_id"].map(lk["snippet"])
    pc["index_text"] = pc["facts_gold"].fillna(pc["snippet"])
    pc["facts_text"] = pc["facts_gold"]
    pc["issues"] = None
    fc = fr[~fr["name_n"].isin(set(full["name_n"])) & fr["label"].notna()].copy()
    fc = fc.reset_index(drop=True)                       # keeps the FIRAC case_id given above
    fc["source"] = "FIRAC"
    fc["outcome"] = fc["label"].map({1: "Accepted", 0: "Rejected"})
    fc["laws_list"] = fc["laws"]
    fc["acts"] = fc["laws"].map(lambda L: sorted({a for a, _ in L}))
    fc["case_type"] = fc["acts"].map(case_type)
    fc["snippet"] = ("Facts: " + fc["facts"] + (" Issues: " + fc["issues"]).where(fc["issues"] != "", "")).str[:1500]
    fc["index_text"] = fc["facts"]
    fc["facts_text"] = fc["facts"]
    keep = ["case_id", "case_name", "source", "date", "year", "case_type", "outcome", "label", "word_count",
            "snippet", "index_text", "facts_text", "issues"]
    corpus = pd.concat([pc[keep], fc[keep]], ignore_index=True)
    corpus["label"] = corpus["label"].astype(int)
    corpus["year"] = corpus["year"].astype("Int64")
    corpus["decade_label"] = corpus["year"].map(decade_label)
    corpus["length_band"] = corpus["word_count"].map(length_band)
    corpus["excerpt"] = corpus["index_text"].str[:600]
    corpus["split_v1"] = corpus["case_id"].map(cases.set_index("case_id")["split"]).fillna("corpus")

    # laws: v1 tables for PredEx cases, FIRAC rules for the rest
    fs = pd.DataFrame([(cid, act, prov) for cid, L in zip(fc["case_id"], fc["laws_list"]) for act, prov in L if prov],
                      columns=["case_id", "act", "provision"])
    fs["law"] = fs["provision"] + ", " + fs["act"]
    stat = pd.concat([v1_stat[v1_stat["case_id"].isin(full["case_id"])], fs], ignore_index=True).drop_duplicates()
    fa = pd.DataFrame([(cid, a) for cid, acts in zip(fc["case_id"], fc["acts"]) for a in acts], columns=["case_id", "act"])
    acts = pd.concat([v1_acts[v1_acts["case_id"].isin(full["case_id"])], fa], ignore_index=True).drop_duplicates()
    corpus["laws_cited"] = corpus["case_id"].map(stat.groupby("case_id").size()).fillna(0).astype(int)

    audit["corpus"] = {"cases": len(corpus), "by_source": corpus["source"].value_counts().to_dict(),
                       "years": [int(corpus["year"].min()), int(corpus["year"].max())],
                       "firac_dropped_as_duplicate_of_predex": int(fr["name_n"].isin(set(full["name_n"])).sum()),
                       "statute_rows": len(stat), "act_rows": len(acts),
                       "case_type_counts": corpus["case_type"].value_counts().to_dict()}

    # ---- 6. write
    full[full["text"].notna()][["case_id", "case_name", "split", "label", "year", "case_type", "text", "facts_gold"]].to_parquet(
        OUT / "full_cases.parquet", index=False)
    facts.drop(columns=["h", "head", "tail"]).to_parquet(OUT / "facts_cases.parquet", index=False)
    corpus.to_parquet(OUT / "corpus.parquet", index=False, compression="zstd")
    stat.to_csv(OUT / "case_statutes.csv", index=False)
    acts.to_csv(OUT / "case_acts.csv", index=False)
    audit["files"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in sorted(OUT.glob("*.*"))}
    (OUT / "audit.json").write_text(json.dumps(audit, indent=2, default=str), encoding="utf-8")
    print(json.dumps(audit, indent=2, default=str))
    ok = audit["facts"]["leak_check_train_vs_eval_names"] == 0 and audit["facts"]["leak_check_train_vs_eval_text"] == 0
    ok = ok and audit["predex"]["leak_check_test_text_in_train"] == 0 and audit["predex"]["leak_check_firac_test_names_in_train"] == 0
    if not ok:
        raise SystemExit("LEAK CHECK FAILED")


if __name__ == "__main__":
    main()
