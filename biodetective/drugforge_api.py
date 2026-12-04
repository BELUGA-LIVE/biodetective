"""Small server-side bridge to DrugForge's public compound lookup API."""

from __future__ import annotations

import ipaddress
import json
import logging
import os
import re
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_DRUGFORGE_URL = "https://drugforge.onrender.com"
MAX_QUERY_CHARS = 1200
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
_LOGGER = logging.getLogger(__name__)


class DrugForgeError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _client_ip(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def _post_json(path: str, payload: dict[str, str], client_ip: str | None) -> dict[str, Any]:
    """Make a bounded JSON request to the fixed public DrugForge service."""
    base_url = os.environ.get("DRUGFORGE_URL", DEFAULT_DRUGFORGE_URL).strip().rstrip("/")
    if not base_url.startswith("https://"):
        raise DrugForgeError(503, "DrugForge is not configured with a secure service URL.")
    body = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "BioDetective/0.4 DrugForge bridge",
    }
    forwarded_ip = _client_ip(client_ip)
    if forwarded_ip:
        # Render's Cloudflare edge supplies this header for the public request.
        # DrugForge uses it for per-visitor rate limiting behind its own proxy.
        headers["CF-Connecting-IP"] = forwarded_ip
    request = Request(f"{base_url}{path}", data=body, headers=headers, method="POST")

    result: Any = None
    for attempt in range(2):
        try:
            with urlopen(request, timeout=75) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise DrugForgeError(502, "DrugForge returned a response that was too large.")
            result = json.loads(raw.decode("utf-8"))
            break
        except HTTPError as exc:
            if exc.code in {500, 502, 503, 504} and attempt == 0:
                _LOGGER.info("DrugForge returned HTTP %s; retrying once after a short delay", exc.code)
                time.sleep(5)
                continue
            _LOGGER.warning("DrugForge request %s returned HTTP %s", path, exc.code)
            if exc.code == 429:
                raise DrugForgeError(429, "DrugForge reached its public lookup limit. Please retry later.") from exc
            if exc.code in {400, 413, 422}:
                raise DrugForgeError(422, "DrugForge could not interpret that compound request.") from exc
            raise DrugForgeError(502, "DrugForge's public data service is temporarily unavailable.") from exc
        except (URLError, TimeoutError, OSError) as exc:
            if attempt == 0:
                _LOGGER.info("DrugForge connection failed (%s); retrying once after a short delay", type(exc).__name__)
                time.sleep(5)
                continue
            _LOGGER.warning("DrugForge request %s failed after retry (%s)", path, type(exc).__name__)
            raise DrugForgeError(502, "BioDetective could not reach DrugForge. Please retry shortly.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            _LOGGER.warning("DrugForge request %s returned unreadable JSON", path)
            raise DrugForgeError(502, "DrugForge returned an unreadable response.") from exc

    if not isinstance(result, dict):
        raise DrugForgeError(502, "DrugForge returned an unexpected response.")
    return result


def search_compound(
    query: str,
    query_type: str = "Auto-detect",
    client_ip: str | None = None,
) -> dict[str, Any]:
    """Resolve a name or SMILES through DrugForge without sending it to an LLM."""
    query = str(query or "").strip()
    if not query:
        raise DrugForgeError(400, "Enter a compound name or SMILES string.")
    if len(query) > MAX_QUERY_CHARS:
        raise DrugForgeError(413, "Search input is limited to 1,200 characters.")
    if query_type not in {"Auto-detect", "Name", "SMILES"}:
        raise DrugForgeError(400, "Choose Auto-detect, compound name, or SMILES input.")

    return _post_json("/api/search", {"query": query, "query_type": query_type}, client_ip)


def load_activities(chembl_id: str, client_ip: str | None = None) -> dict[str, Any]:
    """Retrieve selected public ChEMBL assay records through DrugForge."""
    normalized_id = str(chembl_id or "").strip().upper()
    if not re.fullmatch(r"CHEMBL[0-9A-Z]{1,18}", normalized_id):
        raise DrugForgeError(400, "Choose a valid ChEMBL compound record.")
    return _post_json("/api/activities", {"chembl_id": normalized_id}, client_ip)
