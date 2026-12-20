"""Abuse protection for public deployments (copy to <project>/app/guard.py): per-IP rate limits, a daily LLM budget,
and an optional shared access code. All in-memory (single process)."""
from __future__ import annotations

import hmac
import os
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import HTTPException, Request


def ip_from_forwarded(fwd: str | None, peer: str | None) -> str:
    """The visitor's address behind a proxy. A client can put anything on the LEFT of X-Forwarded-For, but each proxy
    appends what it saw on the right, so the right-most public address is the one the edge proxy saw. Private and
    loopback hops (the platform's internal proxies) are skipped."""
    import ipaddress
    for hop in reversed([h.strip() for h in (fwd or "").split(",") if h.strip()]):
        try:
            ip = ipaddress.ip_address(hop)
        except ValueError:
            continue
        if ip.is_global:
            return str(ip)
    return peer or "unknown"


def client_ip(request: Request) -> str:
    return ip_from_forwarded(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)


class RateLimiter:
    """Sliding-window limit: at most `limit` hits per `window` seconds per key."""

    def __init__(self, limit: int, window: float = 3600.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, what: str) -> None:
        if self.limit <= 0:
            return
        now = time.time()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                retry = int(self.window - (now - q[0])) + 1
                raise HTTPException(
                    429,
                    f"Rate limit: max {self.limit} {what} per {int(self.window // 60)} min. Try again in {retry // 60 + 1} min.",
                    headers={"Retry-After": str(retry)},
                )
            q.append(now)
            if len(self._hits) > 10_000:  # bound memory: drop idle keys
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                    del self._hits[k]


class DailyBudget:
    """Counts LLM calls per UTC day; once exhausted the app answers extractively."""

    def __init__(self, limit: int):
        self.limit = limit
        self._day = ""
        self._count = 0
        self._lock = threading.Lock()

    def take(self) -> bool:
        if self.limit <= 0:
            return True
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._lock:
            if today != self._day:
                self._day, self._count = today, 0
            if self._count >= self.limit:
                return False
            self._count += 1
            return True

    def used(self) -> int:
        """Calls used today (0 after the UTC day rolls over, even before the next call)."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self._lock:
            return self._count if today == self._day else 0


def check_access_code(provided: str | None) -> None:
    expected = os.getenv("APP_ACCESS_CODE", "")
    if not expected:
        return  # open access (default)
    if not provided or not hmac.compare_digest(provided.encode(), expected.encode()):
        raise HTTPException(401, "Access code required")
