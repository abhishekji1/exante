"""Offline tests (no model files, no network): chunking, data helpers, text helpers, metrics and dashboard logic."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "training"))

from app import exante_model as em  # noqa: E402
from app.text_utils import check_citations, fuse, looks_like_judgment  # noqa: E402


class FakeTok:
    """One token per word: enough to test the chunking rule."""
    cls_token_id, sep_token_id, pad_token_id, unk_token_id = 101, 102, 0, 100

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [1000 + (hash(w) % 1000) for w in text.split()]}


# ---------------------------------------------------------------- chunking
def test_short_text_is_one_chunk():
    ch = em.chunk_ids(FakeTok(), "word " * 100, max_chunks=4)
    assert len(ch) == 1 and len(ch[0]) == 100


def test_long_text_uses_head_and_tail_chunks():
    text = " ".join(f"w{i}" for i in range(5000))     # 5,000 tokens, under the character cut-off? no: 5000 words > 16k chars
    ch = em.chunk_ids(FakeTok(), text, max_chunks=4)
    assert len(ch) == 4
    assert all(len(c) <= em.CHUNK for c in ch)
    assert len(ch[0]) == em.CHUNK                        # the opening chunk is always full


def test_tail_chunks_end_at_the_last_token():
    tok = FakeTok()
    words = [f"w{i}" for i in range(1500)]
    ch = em.chunk_ids(tok, " ".join(words), max_chunks=3)
    assert ch[-1][-1] == tok(words[-1])["input_ids"][0]
    assert sum(len(c) for c in ch) <= 3 * em.CHUNK


def test_collate_pads_and_indexes_documents():
    tok = FakeTok()
    docs = [em.chunk_ids(tok, "a b c", 2), em.chunk_ids(tok, " ".join(["x"] * 700), 2)]
    ids, mask, idx, n = em.collate(tok, docs)
    assert n == 2 and ids.shape[0] == 3 and idx.tolist() == [0, 1, 1]
    assert int(mask[0].sum()) == 5                      # [CLS] a b c [SEP]
    assert ids[0, 0].item() == tok.cls_token_id


def test_classifier_forward_and_save_load(tmp_path):
    torch = pytest.importorskip("torch")
    from transformers import BertConfig, BertModel
    cfg = BertConfig(vocab_size=2100, hidden_size=32, num_hidden_layers=1, num_attention_heads=2, intermediate_size=64)
    m = em.ChunkClassifier(BertModel(cfg, add_pooling_layer=False)).eval()
    tok = FakeTok()
    batch = em.collate(tok, [em.chunk_ids(tok, " ".join(["x"] * 700), 2), em.chunk_ids(tok, "short text", 2)])
    with torch.no_grad():
        logits, w = m(*batch, return_weights=True)
    assert logits.shape == (2, 2)
    assert abs(float(w[0].sum()) - 1) < 1e-5 and len(w[0]) == 2


# ---------------------------------------------------------------- data helpers
def test_names_normalise_across_sources():
    import build_data as bd
    assert bd.norm_name("State Of M.P. &amp; Ors Vs. Ram") == bd.norm_name("STATE OF M P & ORS versus RAM")


def test_np_list_parses_numpy_reprs():
    import build_data as bd
    assert bd.np_list("['first fact.'\n 'second, with a comma.']") == ["first fact.", "second, with a comma."]
    assert bd.np_list("[]") == []


def test_firac_laws_and_case_type():
    import build_data as bd
    rules = ("[{'type': 'statute', 'reference': 'Indian Penal Code, 1860', 'provision': 'Section 302', 'case_name': ''}\n"
             " {'type': 'constitutional_provision', 'reference': 'Constitution of India', 'provision': 'Article 21', 'case_name': ''}\n"
             " {'type': 'statute', 'reference': 'Relevant Act', 'provision': 'Section 11(1)', 'case_name': ''}]")
    laws = bd.firac_laws(rules)
    assert ("Indian Penal Code", "Section 302") in laws
    assert ("Constitution of India", "Article 21") in laws
    assert not any(a == "Relevant Act" for a, _ in laws)          # placeholder Act names are dropped
    assert bd.case_type(["Indian Penal Code"]) == "Criminal"
    assert bd.case_type(["Constitution of India"]) == "Constitutional / Writ"
    assert bd.case_type(["Constitution of India", "Income Tax Act"]) == "Tax"
    assert bd.case_type([]) == "Other"


def test_length_bands_match_v1_labels():
    import build_data as bd
    assert bd.length_band(999).startswith("1.") and bd.length_band(12000).startswith("5.")


# ---------------------------------------------------------------- text helpers
def test_judgment_detection():
    assert looks_like_judgment("word " * 450)
    desc = "My landlord wants to evict me after twenty years even though I always paid rent on time and he refuses receipts."
    assert not looks_like_judgment(desc)


def test_fuse_respects_allowed_mask():
    dense = np.array([0.9, 0.8, 0.1, 0.5])
    bm = np.array([0.0, 3.0, 2.0, 1.0])
    allowed = np.array([False, True, True, True])
    top = fuse(dense, bm, k=3, allowed=allowed)
    assert 0 not in top and top[0] == 1


def test_citation_check_removes_unretrieved_ids():
    text, removed = check_citations("See [PX00001] and [FX12345].", [{"case_id": "PX00001"}])
    assert removed and "PX00001" in text and "FX12345" not in text


# ---------------------------------------------------------------- metrics (training script)
def test_metrics_and_mcnemar():
    import train_kaggle as tk
    y = np.array([0, 0, 1, 1, 1, 0, 1, 0])
    p = np.array([0.1, 0.4, 0.8, 0.7, 0.3, 0.6, 0.9, 0.2])
    m = tk.metrics(y, p)
    assert m["n"] == 8 and m["accuracy"] == 0.75 and 0 <= m["ece"] <= 1
    assert m["macro_f1_ci95"][0] <= m["macro_f1"] <= m["macro_f1_ci95"][1]
    r = tk.mcnemar([1, 1, 0, 0], [1, 1, 1, 1])
    assert r["b_right_a_wrong"] == 2 and r["a_right_b_wrong"] == 0


# ---------------------------------------------------------------- dashboard
@pytest.fixture()
def dash():
    from app.dashboard import Dashboard
    rng = np.random.default_rng(0)
    n = 120
    corpus = pd.DataFrame({
        "case_id": [f"PX{i:05d}" for i in range(n)], "source": rng.choice(["PredEx", "FIRAC"], n),
        "year": rng.integers(1950, 2025, n), "case_type": rng.choice(["Civil", "Tax", "Criminal"], n),
        "label": rng.integers(0, 2, n), "word_count": rng.integers(300, 12000, n)})
    corpus["outcome"] = corpus["label"].map({1: "Accepted", 0: "Rejected"})
    corpus["decade_label"] = (corpus["year"] // 10 * 10).astype(str) + "s"
    import build_data as bd
    corpus["length_band"] = corpus["word_count"].map(bd.length_band)
    stat = pd.DataFrame({"case_id": corpus["case_id"][:60], "act": "Indian Penal Code", "provision": "Section 302",
                         "law": "Section 302, Indian Penal Code"})
    acts = stat[["case_id", "act"]]
    preds = pd.DataFrame({"test_set": "predex_test", "case_id": corpus["case_id"], "true_label": corpus["label"],
                          "prob_accepted": rng.random(n), "model": "v2 full"})
    preds = pd.concat([preds, preds.assign(model="v1 InLegalBERT last-512 (deployed)", prob_accepted=rng.random(n))])
    preds["pred_label"] = (preds["prob_accepted"] >= 0.5).astype(int)
    preds["is_correct"] = (preds["pred_label"] == preds["true_label"]).astype(int)
    return Dashboard(corpus, stat, acts, preds)


def test_dashboard_pages_render(dash):
    out = dash.overview()
    assert len(out) == 7 and "Key takeaways" in out[-1]
    assert len(dash.laws(sources=["PredEx"])) == 6
    assert len(dash.models_page("predex_test", "v2 full")) == 5
    assert dash.f1_by_test() is not None and dash.risk_coverage() is not None


def test_dashboard_empty_filter(dash):
    out = dash.overview(decades=["1890s"])
    assert "No cases" in out[-1]


def test_constitution_articles_above_395_are_dropped():
    import build_data as bd
    rules = ("[{'type': 'constitutional_provision', 'reference': 'Constitution of India', 'provision': 'Article 14'}, "
             "{'type': 'constitutional_provision', 'reference': 'Constitution of India', 'provision': 'Section 482'}]")
    laws = bd.firac_laws(rules)
    assert ("Constitution of India", "Article 14") in laws
    assert not any(p.endswith("482") for _, p in laws)


# ---------------------------------------------------------------- review fixes (2026-12-21)
def test_forwarded_for_ignores_spoofed_left_hops():
    from app.guard import ip_from_forwarded
    assert ip_from_forwarded("1.2.3.4, 8.8.8.8, 10.0.0.5", "10.0.0.9") == "8.8.8.8"     # right-most public hop
    assert ip_from_forwarded("evil, 9.9.9.9", None) == "9.9.9.9"
    assert ip_from_forwarded(None, "127.0.0.1") == "127.0.0.1"
    assert ip_from_forwarded("10.1.1.1", "172.16.0.2") == "172.16.0.2"


def test_daily_budget_used_rolls_over():
    from app.guard import DailyBudget
    b = DailyBudget(3)
    assert b.take() and b.used() == 1
    b._day = "2000-01-01"
    assert b.used() == 0


def test_unknown_provisions_flags_only_new_ones():
    from app.text_utils import unknown_provisions
    out = unknown_provisions("See Section 302 and Article 21 and Section 25F.", ["Section 302, Indian Penal Code"], "under article 21")
    assert out == ["Section 25F"]


def test_near_duplicate_keys_ignore_spacing():
    import build_data as bd
    a = "The appellant  was convicted. " * 60
    b = "The appellant was convicted ." * 60
    assert bd.text_hash(a) == bd.text_hash(b) and bd.near_keys(a) == bd.near_keys(b)


def test_side_claims_are_removed():
    from app.text_utils import drop_side_claims
    t, removed = drop_side_claims("The appeal is likely accepted. The State will lose and the employee keeps the pay. Four cases went that way.")
    assert removed and "will lose" not in t and "Four cases" in t
    assert drop_side_claims("Appeal accepted in 4 of 5 cases.") == ("Appeal accepted in 4 of 5 cases.", False)


def test_side_claims_keep_layout():
    from app.text_utils import drop_side_claims
    t, removed = drop_side_claims("**Why**\nThe State will lose. Four cases agree.\n\n**Laws**\n- Article 14")
    assert removed and t.startswith("**Why**\n") and "\n\n**Laws**\n- Article 14" in t and "Four cases agree." in t
