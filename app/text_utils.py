"""Pure helpers used by the model service (no model files needed, so CI can test them)."""
from __future__ import annotations

import re

import numpy as np

CASE_ID = re.compile(r"\b(?:PX|FX)\d{5}\b")
MARKERS = re.compile(r"\b(appellants?|respondents?|high court|learned counsel|impugned|petitioners?|trial court|hon'?ble|"
                     r"section \d+|article \d+|judgment|tribunal|appellate|assessee|s\. ?\d+|order dated|the court)\b", re.I)


def clean(t: str) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def looks_like_judgment(t: str) -> bool:
    """A pasted judgment is long, or medium length with several court-style markers; anything else is a description."""
    words = len(t.split())
    return words >= 400 or (words >= 150 and len(MARKERS.findall(t)) >= 4)


def fuse(dense: np.ndarray, bm: np.ndarray, k: int = 5, n: int = 60, allowed: np.ndarray | None = None) -> list[int]:
    """Reciprocal rank fusion (Cormack et al. 2009) of two score vectors; rows not allowed are never returned."""
    fused: dict[int, float] = {}
    for scores in (dense, bm):
        s = scores.astype(float) if allowed is None else np.where(allowed, scores, -np.inf)
        for rank, j in enumerate(np.argsort(-s)[:n]):
            if np.isfinite(s[j]):
                fused[int(j)] = fused.get(int(j), 0) + 1 / (60 + rank + 1)
    return sorted(fused, key=fused.get, reverse=True)[:k]


def check_citations(text: str, cards: list[dict]) -> tuple[str, bool]:
    """Replace any case ID the LLM cited that was not one of the retrieved similar cases."""
    allowed = {c["case_id"] for c in cards}
    bad = {c for c in CASE_ID.findall(text) if c not in allowed}
    for b in bad:
        text = re.sub(rf"\[?\*?{b}\*?\]?", "an unrelated case", text)
    return text, bool(bad)
