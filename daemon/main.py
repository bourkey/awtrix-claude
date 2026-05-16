from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Optional

from display import build_payload, push
from oauth_token import TokenState, exchange
from poller import poll

# ---------------------------------------------------------------------------
# Structured JSON logging
# ---------------------------------------------------------------------------

class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        obj: dict = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname.lower(),
            "event": record.getMessage(),
        }
        if record.exc_info:
            obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(obj)


def _setup_logging() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JsonFormatter())
    logging.root.setLevel(logging.INFO)
    logging.root.addHandler(handler)


log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Health server
# ---------------------------------------------------------------------------

# Written by asyncio thread, read by health server thread.
# Assignments to a single Python name are atomic under CPython's GIL.
# If running under free-threaded Python (3.13+ no-GIL), add a threading.Lock.
_last_cycle_at: float = 0.0
_poll_interval: int = 60


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/healthz":
            self.send_response(404)
            self.end_headers()
            return
        age = time.time() - _last_cycle_at
        alive = age < (_poll_interval * 3)
        self.send_response(200 if alive else 503)
        self.end_headers()
        self.wfile.write(b"ok" if alive else b"stalled")

    def log_message(self, *_args) -> None:
        pass  # suppress per-request access logs


def _run_health_server() -> None:
    HTTPServer(("0.0.0.0", 8080), _HealthHandler).serve_forever()

# ---------------------------------------------------------------------------
# Env helpers
# ---------------------------------------------------------------------------

def _require(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        print(f"FATAL: missing required env var {name}", file=sys.stderr)
        raise SystemExit(1)
    return value


def _optional(name: str) -> Optional[str]:
    return os.environ.get(name, "").strip() or None


def _validated_ip(raw: str) -> str:
    try:
        ipaddress.ip_address(raw)
        return raw
    except ValueError:
        print(
            f"FATAL: AWTRIX_IP '{raw}' is not a valid IP address "
            "(hostnames not accepted; use a numeric IP to prevent SSRF via ConfigMap)",
            file=sys.stderr,
        )
        raise SystemExit(1)


def _validated_poll_interval() -> int:
    raw = os.environ.get("POLL_INTERVAL", "60")
    try:
        value = int(raw)
        if value < 30:
            raise ValueError("minimum is 30")
        return value
    except ValueError as exc:
        print(f"FATAL: invalid POLL_INTERVAL '{raw}': {exc}", file=sys.stderr)
        raise SystemExit(1)

# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

async def main() -> None:
    global _last_cycle_at, _poll_interval

    _setup_logging()

    refresh_token = _require("OAUTH_REFRESH_TOKEN")
    awtrix_ip = _validated_ip(_require("AWTRIX_IP"))

    awtrix_port = os.environ.get("AWTRIX_PORT", "").strip() or "80"
    app_name = os.environ.get("AWTRIX_APP_NAME", "claude").strip()
    icon = _optional("AWTRIX_ICON")
    client_id = _optional("OAUTH_CLIENT_ID")
    _poll_interval = _validated_poll_interval()

    awtrix_url = f"http://{awtrix_ip}:{awtrix_port}/api/custom?name={app_name}"

    log.info("event=startup awtrix_url=%r poll_interval=%d icon=%r", awtrix_url, _poll_interval, icon)

    threading.Thread(target=_run_health_server, daemon=True).start()

    # expires_at=0 forces an immediate refresh before the first poll.
    state = TokenState(access_token="", refresh_token=refresh_token, expires_at=0.0)
    _last_cycle_at = time.time()  # start healthy; first real cycle updates it

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()

    def _on_signal(*_) -> None:
        log.info("event=shutdown_signal")
        stop.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _on_signal)

    # Define once outside the loop — closure over `state` (nonlocal) and `client_id`.
    async def _on_401() -> Optional[str]:
        nonlocal state
        try:
            state = await exchange(state, client_id, stop=stop)
            return state.access_token
        except Exception:
            return None

    while not stop.is_set():

        # --- token refresh phase ---
        if state.needs_refresh():
            try:
                state = await exchange(state, client_id, stop=stop)
            except SystemExit:
                raise
            except Exception as exc:
                log.error("event=token_refresh_failed error=%r skipping_cycle=true", exc)
                try:
                    await asyncio.wait_for(stop.wait(), timeout=float(_poll_interval))
                except asyncio.TimeoutError:
                    pass
                continue

        if stop.is_set():
            break

        # --- poll phase ---
        usage = await poll(state.access_token, _on_401)

        # --- push phase ---
        if usage is not None:
            payload = build_payload(
                session_pct=usage.session_pct,
                weekly_pct=usage.weekly_pct,
                poll_interval=_poll_interval,
                icon=icon,
            )
            await push(awtrix_url, payload)
            log.info(
                "event=cycle_complete session_pct=%s weekly_pct=%s",
                usage.session_pct,
                usage.weekly_pct,
            )

        # Update liveness timestamp after every completed cycle (success or API error).
        # Three consecutive failures will eventually cause the liveness probe to fail
        # and K8s to restart the pod — this is intentional behaviour.
        _last_cycle_at = time.time()

        try:
            await asyncio.wait_for(stop.wait(), timeout=float(_poll_interval))
        except asyncio.TimeoutError:
            pass

    log.info("event=shutdown_complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
