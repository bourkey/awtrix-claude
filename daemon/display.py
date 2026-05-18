from __future__ import annotations

import logging
import math
from typing import Optional

import httpx

log = logging.getLogger(__name__)


def _color(pct: int) -> str:
    if pct >= 95:
        return "#FF0000"
    if pct >= 80:
        return "#FF8800"
    if pct >= 60:
        return "#FFFF00"
    return "#00FF00"


def _fmt(pct: Optional[int]) -> str:
    return f"{pct}%" if pct is not None else "--"


def build_payload(
    session_pct: Optional[int],
    weekly_pct: Optional[int],
    poll_interval: int,
    icon: Optional[str] = None,
) -> dict:
    text = f"5h:{_fmt(session_pct)} 7d:{_fmt(weekly_pct)}"
    progress = session_pct if session_pct is not None else 0

    available = [v for v in (session_pct, weekly_pct) if v is not None]
    worst = max(available) if available else 0

    payload: dict = {
        "text": text,
        "progress": progress,
        "progressC": _color(worst),
        "progressBC": "#222222",
        "duration": 30,
        "lifetime": math.ceil(poll_interval * 2.5),
    }
    if icon:
        payload["icon"] = int(icon) if icon.isdigit() else icon
    return payload


async def push(awtrix_url: str, payload: dict) -> None:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(awtrix_url, json=payload)
            resp.raise_for_status()
        log.info("event=display_pushed text=%r", payload["text"])
    except httpx.HTTPError as exc:
        log.error("event=display_push_failed error=%r", exc)
