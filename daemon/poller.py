from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import httpx

log = logging.getLogger(__name__)

API_URL = "https://api.anthropic.com/v1/messages"
API_BODY = {
    "model": "claude-haiku-4-5-20251001",
    "max_tokens": 1,
    "messages": [{"role": "user", "content": "hi"}],
}
_BASE_HEADERS = {
    "anthropic-version": "2023-06-01",
    "anthropic-beta": "oauth-2025-04-20",
    "content-type": "application/json",
}


@dataclass
class UsageData:
    session_pct: Optional[int]  # 5h utilisation 0–100, or None if header absent
    weekly_pct: Optional[int]   # 7d utilisation 0–100, or None if header absent


def _pct(raw: Optional[str]) -> Optional[int]:
    if raw is None:
        return None
    try:
        return int(round(float(raw) * 100))
    except (ValueError, TypeError):
        return None


async def poll(access_token: str) -> Optional[UsageData]:
    """Poll the Anthropic API for rate-limit headers."""
    headers = {**_BASE_HEADERS, "authorization": f"Bearer {access_token}"}
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(API_URL, headers=headers, json=API_BODY)
    except httpx.HTTPError as exc:
        log.error("event=api_network_error error=%r", exc)
        return None

    if resp.status_code == 401:
        log.error("event=api_401 hint='token expired — re-run: claude setup-token'")
        return None
    if resp.status_code == 400:
        log.warning("event=api_400_possible_beta_deprecation body=%r", resp.text[:500])
        return None
    if not resp.is_success:
        log.error("event=api_error status=%d", resp.status_code)
        return None

    h = resp.headers
    return UsageData(
        session_pct=_pct(h.get("anthropic-ratelimit-unified-5h-utilization")),
        weekly_pct=_pct(h.get("anthropic-ratelimit-unified-7d-utilization")),
    )
