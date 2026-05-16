from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass
from typing import Optional

import httpx

log = logging.getLogger(__name__)

TOKEN_ENDPOINT = "https://api.anthropic.com/token"
EXPIRY_BUFFER_SECS = 60

_first_refresh_logged = False


@dataclass
class TokenState:
    access_token: str
    refresh_token: str
    expires_at: float  # Unix timestamp; 0.0 forces immediate refresh

    def needs_refresh(self) -> bool:
        return time.time() >= (self.expires_at - EXPIRY_BUFFER_SECS)


async def _post(refresh_token: str, client_id: Optional[str] = None) -> httpx.Response:
    data: dict = {"grant_type": "refresh_token", "refresh_token": refresh_token}
    if client_id:
        data["client_id"] = client_id
    async with httpx.AsyncClient(timeout=20.0) as client:
        return await client.post(TOKEN_ENDPOINT, data=data)


async def exchange(
    state: TokenState,
    client_id: Optional[str] = None,
    stop: Optional[asyncio.Event] = None,
) -> TokenState:
    """Refresh the access token, retrying on transient failures with jittered backoff."""
    global _first_refresh_logged
    backoff = 1

    while True:
        try:
            # Pass client_id on first attempt if we already know it's required.
            resp = await _post(state.refresh_token, client_id)

            if resp.status_code == 400:
                try:
                    error = resp.json().get("error", "")
                except Exception:
                    error = ""

                if error == "invalid_client" and not client_id:
                    log.critical(
                        "event=token_fatal error=invalid_client "
                        "hint='Set OAUTH_CLIENT_ID env var; see CLAUDE.md for discovery'"
                    )
                    raise SystemExit(1)

                elif error == "invalid_client" and client_id:
                    log.critical(
                        "event=token_fatal error=invalid_client_wrong_value "
                        "hint='OAUTH_CLIENT_ID is set but rejected by server; check the value'"
                    )
                    raise SystemExit(1)

                elif error == "invalid_grant":
                    # PKCE code_verifier is unavailable from a stored refresh token.
                    log.critical(
                        "event=token_fatal error=invalid_grant "
                        "hint='Server may require PKCE code_verifier; re-run setup.sh'"
                    )
                    raise SystemExit(1)

            resp.raise_for_status()

            try:
                body = resp.json()
                access_token = body["access_token"]
            except (Exception, KeyError) as exc:
                raise httpx.HTTPError(f"malformed token response: {exc}") from exc

            # Log response keys once at DEBUG to reveal expires_in vs expires_at format.
            # Remove or downgrade once the expiry field is confirmed for this deployment.
            if not _first_refresh_logged:
                log.debug("event=token_response_keys keys=%s", sorted(body.keys()))
                _first_refresh_logged = True

            now = time.time()
            if "expires_at" in body:
                expires_at = float(body["expires_at"])
            elif "expires_in" in body:
                expires_at = now + float(body["expires_in"])
            else:
                log.warning("event=token_no_expiry_field assuming=3600s")
                expires_at = now + 3600.0

            return TokenState(
                access_token=access_token,
                refresh_token=body.get("refresh_token", state.refresh_token),
                expires_at=expires_at,
            )

        except SystemExit:
            raise
        except httpx.HTTPError as exc:
            jitter = random.uniform(0, backoff * 0.2)
            log.error("event=token_endpoint_error error=%r retry_in=%.1fs", exc, backoff + jitter)
            wait = backoff + jitter
            if stop is not None:
                try:
                    await asyncio.wait_for(stop.wait(), timeout=wait)
                    return state  # stop was set; caller will exit
                except asyncio.TimeoutError:
                    pass
            else:
                await asyncio.sleep(wait)
            backoff = min(backoff * 2, 60)
