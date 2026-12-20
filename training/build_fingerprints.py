"""Passage fingerprints of every PredEx judgment, so the app never offers a pasted case (or a passage of it) as its own
"similar case". Run after training, once the artifacts folder exists:

    python training/build_fingerprints.py <artifacts dir>      # writes <artifacts>/index/shingles.npz

Rows follow <artifacts>/data/corpus.parquet. Source texts: prepared/full_cases.parquet.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.text_utils import shingle_hashes  # noqa: E402


def main(art: Path) -> None:
    corpus = pd.read_parquet(art / "data" / "corpus.parquet", columns=["case_id"])
    row = {c: i for i, c in enumerate(corpus["case_id"])}
    full = pd.read_parquet(ROOT / "prepared" / "full_cases.parquet", columns=["case_id", "text"])
    hs, rs = [], []
    for cid, text in zip(full["case_id"], full["text"]):
        if cid in row:
            h = shingle_hashes(text)
            hs.append(h)
            rs.append(np.full(len(h), row[cid], dtype=np.int32))
    h, r = np.concatenate(hs), np.concatenate(rs)
    o = np.argsort(h, kind="stable")
    np.savez_compressed(art / "index" / "shingles.npz", hashes=h[o], rows=r[o])
    print(f"{len(hs):,} judgments, {len(h):,} fingerprints -> {art / 'index' / 'shingles.npz'}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
