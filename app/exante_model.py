"""ExAnte v2 chunked classifier, shared by training (Kaggle) and serving (the Space).

A long judgment is cut into 510-token chunks: the opening chunk (parties, lower-court history, facts) and the last
few chunks (the arguments and reasoning just before the removed decision). Each chunk goes through InLegalBERT;
a small attention layer learns how much each chunk matters and pools them into one case vector; a linear head
gives the two-class logits. Short inputs (facts, descriptions) simply use one or two chunks.

Hierarchical reading beat last-512-token truncation by about 6 macro-F1 on ILDC (Malik et al., ACL 2021).
"""
from __future__ import annotations

import json
from pathlib import Path

import torch
from torch import nn

CHUNK = 510                 # tokens per chunk, plus [CLS] and [SEP]
HEAD_CHARS, TAIL_CHARS = 4000, 12000   # only this much raw text is tokenised: enough for 1 head + 4 tail chunks


class ChunkClassifier(nn.Module):
    def __init__(self, encoder: nn.Module, n_labels: int = 2, dropout: float = 0.1):
        super().__init__()
        self.enc = encoder
        h = encoder.config.hidden_size
        self.att = nn.Sequential(nn.Linear(h, h // 2), nn.Tanh(), nn.Linear(h // 2, 1))
        self.drop = nn.Dropout(dropout)
        self.head = nn.Linear(h, n_labels)

    def forward(self, input_ids, attention_mask, doc_index, n_docs: int, return_weights: bool = False):
        cls = self.enc(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state[:, 0].float()
        score = self.att(cls).squeeze(-1)
        pooled, weights = [], []
        for d in range(n_docs):
            m = doc_index == d
            a = torch.softmax(score[m], dim=0)
            pooled.append((a.unsqueeze(-1) * cls[m]).sum(0))
            weights.append(a)
        logits = self.head(self.drop(torch.stack(pooled)))
        return (logits, weights) if return_weights else logits


def chunk_ids(tok, text: str, max_chunks: int) -> list[list[int]]:
    """Token-ID chunks for one document: head chunk + up to (max_chunks - 1) chunks from the end."""
    text = text or ""
    if len(text) > HEAD_CHARS + TAIL_CHARS:
        head = tok(text[:HEAD_CHARS], add_special_tokens=False)["input_ids"][:CHUNK]
        ids = head + tok(text[-TAIL_CHARS:], add_special_tokens=False)["input_ids"]
    else:
        ids = tok(text, add_special_tokens=False)["input_ids"]
    if not ids:
        ids = [tok.unk_token_id]
    if len(ids) <= CHUNK or max_chunks == 1:
        return [ids[:CHUNK]] if max_chunks > 1 or len(ids) <= CHUNK else [ids[-CHUNK:]]
    head, rest = ids[:CHUNK], ids[CHUNK:]
    rest = rest[-(max_chunks - 1) * CHUNK:]
    tails = []
    end = len(rest)
    while end > 0 and len(tails) < max_chunks - 1:
        tails.append(rest[max(0, end - CHUNK):end])
        end -= CHUNK
    return [head] + tails[::-1]


def collate(tok, docs: list[list[list[int]]], device="cpu"):
    """Flatten the chunks of several documents into one padded batch."""
    seqs, idx = [], []
    for d, chunks in enumerate(docs):
        for c in chunks:
            seqs.append([tok.cls_token_id] + c + [tok.sep_token_id])
            idx.append(d)
    L = max(len(s) for s in seqs)
    ids = torch.full((len(seqs), L), tok.pad_token_id, dtype=torch.long)
    mask = torch.zeros((len(seqs), L), dtype=torch.long)
    for i, s in enumerate(seqs):
        ids[i, :len(s)] = torch.tensor(s)
        mask[i, :len(s)] = 1
    return ids.to(device), mask.to(device), torch.tensor(idx, device=device), len(docs)


def save(model: ChunkClassifier, tok, out_dir: Path, meta: dict) -> None:
    """Weights as fp16 safetensors (half the size; evaluated after the round trip), plus encoder config, tokenizer, meta."""
    from safetensors.torch import save_file
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sd = {k: v.detach().to("cpu", torch.float16).contiguous() for k, v in model.state_dict().items()}
    save_file(sd, str(out_dir / "model.safetensors"))
    model.enc.config.save_pretrained(out_dir)
    tok.save_pretrained(out_dir)
    (out_dir / "exante.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def load(model_dir: Path, device="cpu"):
    """Rebuild the classifier from a saved folder without any network access."""
    from safetensors.torch import load_file
    from transformers import AutoConfig, AutoModel, AutoTokenizer
    model_dir = Path(model_dir)
    meta = json.loads((model_dir / "exante.json").read_text(encoding="utf-8"))
    enc = AutoModel.from_config(AutoConfig.from_pretrained(model_dir), add_pooling_layer=False)
    m = ChunkClassifier(enc)
    sd = {k: v.float() for k, v in load_file(str(model_dir / "model.safetensors")).items()}
    missing, unexpected = m.load_state_dict(sd, strict=False)
    bad = [k for k in missing if not k.startswith("enc.pooler")]
    if bad or unexpected:
        raise RuntimeError(f"weights do not match the model: missing={bad[:5]} unexpected={unexpected[:5]}")
    tok = AutoTokenizer.from_pretrained(model_dir)
    return m.to(device).eval(), tok, meta
