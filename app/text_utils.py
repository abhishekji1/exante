"""Pure helpers used by the model service (no model files needed, so CI can test them)."""
from __future__ import annotations

import re

import numpy as np

CASE_ID = re.compile(r"\b(?:PX|FX)\d{5}\b")
MARKERS = re.compile(r"\b(appellants?|respondents?|high court|learned counsel|impugned|petitioners?|trial court|hon'?ble|"
                     r"section \d+|article \d+|judgment|tribunal|appellate|assessee|s\. ?\d+|order dated|the court)\b", re.I)


def norm_text(t: str) -> str:
    """Letters and digits only, lower case: copies that differ in spacing or punctuation compare equal."""
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


PROVISION = re.compile(r"\b(Section|Article)s?\s+(\d+[A-Z]{0,2})\b", re.I)


def unknown_provisions(text: str, allowed_laws: list[str], source: str) -> list[str]:
    """Sections and Articles the LLM named that are neither in the retrieved law list nor in the user's text."""
    known = {(k.lower(), n.upper()) for k, n in PROVISION.findall(" ".join(allowed_laws) + " " + (source or ""))}
    out = []
    for k, n in PROVISION.findall(text or ""):
        key = (k.lower(), n.upper())
        if key not in known and f"{k.capitalize()} {n.upper()}" not in out:
            out.append(f"{k.capitalize()} {n.upper()}")
    return out


def shingle_hashes(text: str, k: int = 8, mod: int = 8) -> np.ndarray:
    """Sampled fingerprints of a text: CRC32 of every k-word window (lower-case words), keeping those divisible by mod.
    Two texts that share a passage share these values; unrelated cases share almost none."""
    import zlib
    w = re.findall(r"[a-z0-9]+", (text or "").lower())
    hs = {zlib.crc32(" ".join(w[i:i + k]).encode()) for i in range(max(0, len(w) - k + 1))}
    return np.array(sorted(h for h in hs if h % mod == 0), dtype=np.uint32)


def shared_rows(q: np.ndarray, hashes: np.ndarray, rows: np.ndarray, n_rows: int, min_shared: int = 4,
                min_frac: float = 0.2) -> np.ndarray:
    """Rows whose text shares at least max(min_shared, min_frac of the query's fingerprints) with the query."""
    if not len(q) or not len(hashes):
        return np.zeros(0, dtype=int)
    lo, hi = np.searchsorted(hashes, q, "left"), np.searchsorted(hashes, q, "right")
    hit = np.concatenate([rows[a:b] for a, b in zip(lo, hi) if b > a] or [np.zeros(0, dtype=rows.dtype)])
    counts = np.bincount(hit, minlength=n_rows)
    return np.flatnonzero(counts >= max(min_shared, int(min_frac * len(q))))


SIDE = re.compile(r"\b(in favou?r of|will (?:win|lose)|would (?:win|lose)|(?:wins|won|loses|lost) (?:the|its|his|her|their)\b)", re.I)


def drop_side_claims(text: str) -> tuple[str, bool]:
    """Remove sentences that say which party wins or is favoured (the LLM often misreads who the appellant is)."""
    pieces = re.split(r"((?<=[.!?])[ \t]+|\n+)", text or "")          # sentences and the separators between them
    out, removed = [], False
    for i in range(0, len(pieces), 2):
        sent, sep = pieces[i], pieces[i + 1] if i + 1 < len(pieces) else ""
        if SIDE.search(sent):
            removed = True
            out.append("\n" * sep.count("\n"))                         # keep line breaks, drop the sentence
        else:
            out.append(sent + sep)
    return ("".join(out) if removed else text), removed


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
