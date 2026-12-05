"""Process-local request limits for public BioDetective API routes."""
from __future__ import annotations

from collections import OrderedDict, deque
import hashlib
import hmac
import ipaddress
import math
import os
import secrets
import threading
import time
from typing import Deque

from fastapi import Request


# Limits are requests per window, scoped to one API route and client address.
_ROUTE_WINDOWS: dict[str, tuple[tuple[int, int], ...]] = {
    "/api/chat": ((60, 12), (3600, 60)),
    "/api/investigate": ((60, 6), (3600, 30)),
    "/api/transcribe": ((60, 3), (3600, 30)),
    "/api/drugforge/search": ((60, 20), (3600, 200)),
    "/api/drugforge/activities": ((60, 10), (3600, 100)),
}
_RETENTION_SECONDS = 3600
_MAX_BUCKETS = 10_000
_CLEANUP_INTERVAL_SECONDS = 60
_TRUST_CLOUDFLARE_CLIENT_IP = os.environ.get("RENDER", "").lower() == "true"
_FINGERPRINT_SECRET = secrets.token_bytes(32)
_LOCK = threading.Lock()
_BUCKETS: OrderedDict[tuple[str, bytes], Deque[float]] = OrderedDict()
_LAST_CLEANUP = 0.0


def _client_fingerprint(request: Request) -> bytes:
    address_text = ""
    if _TRUST_CLOUDFLARE_CLIENT_IP:
        # Render public web services receive Cloudflare's edge-set client IP.
        address_text = request.headers.get("cf-connecting-ip", "").strip()

    try:
        normalized_address = ipaddress.ip_address(address_text).compressed if address_text else ""
    except ValueError:
        normalized_address = ""

    if not normalized_address:
        # Local runs use the socket peer. Do not trust caller-supplied X-Forwarded-For.
        client = request.client
        socket_address = client.host if client else ""
        try:
            normalized_address = ipaddress.ip_address(socket_address).compressed
        except ValueError:
            normalized_address = "unknown"

    return hmac.new(
        _FINGERPRINT_SECRET,
        normalized_address.encode("ascii"),
        hashlib.sha256,
    ).digest()


def retry_after_seconds(request: Request) -> int | None:
    """Return a cooldown for a limited POST route, or None when it may proceed."""
    if request.method != "POST":
        return None

    windows = _ROUTE_WINDOWS.get(request.url.path)
    if windows is None:
        return None

    now = time.monotonic()
    bucket_key = (request.url.path, _client_fingerprint(request))

    global _LAST_CLEANUP
    with _LOCK:
        if now - _LAST_CLEANUP >= _CLEANUP_INTERVAL_SECONDS:
            cutoff = now - _RETENTION_SECONDS
            expired_keys = [
                key for key, events in _BUCKETS.items()
                if not events or events[-1] <= cutoff
            ]
            for key in expired_keys:
                _BUCKETS.pop(key, None)
            _LAST_CLEANUP = now

        events = _BUCKETS.get(bucket_key)
        if events is None:
            events = deque()
            _BUCKETS[bucket_key] = events
        else:
            _BUCKETS.move_to_end(bucket_key)

        cutoff = now - _RETENTION_SECONDS
        while events and events[0] <= cutoff:
            events.popleft()

        retry_after = 0
        for window_seconds, limit in windows:
            recent = [event_at for event_at in events if event_at > now - window_seconds]
            if len(recent) >= limit:
                cooldown = math.ceil(recent[-limit] + window_seconds - now)
                retry_after = max(retry_after, cooldown)

        if retry_after:
            return max(1, retry_after)

        events.append(now)
        while len(_BUCKETS) > _MAX_BUCKETS:
            _BUCKETS.popitem(last=False)

    return None
