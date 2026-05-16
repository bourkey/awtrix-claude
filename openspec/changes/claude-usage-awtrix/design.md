## Context

Greenfield project. No existing code. The Anthropic rate-limit headers (`anthropic-ratelimit-unified-5h-utilization`, `anthropic-ratelimit-unified-7d-utilization`) are only available as response headers on API calls made with a Claude Code OAuth access token — not via a dedicated usage endpoint. The Awtrix3 is already running its own firmware; we interact with it exclusively via its HTTP API. The cluster is self-hosted; images are stored in a private Harbor registry at `harbor.int.bourkey.dev` and built by Gitea Actions.

## Goals / Non-Goals

**Goals:**
- Ambient, always-on Claude Code usage display on the Awtrix3 LED matrix
- Fully autonomous K8s daemon — no manual token rotation after initial setup
- Shippable: setup reproducible from documentation alone

**Non-Goals:**
- Historical usage trending or persistence (stateless daemon, no database)
- Multi-user or multi-account support
- MQTT transport (HTTP API is sufficient and simpler)
- Supporting non-macOS token extraction (Linux path is possible but not in scope)

## Decisions

### OAuth refresh token stored in K8s Secret

**Decision:** Extract the `refreshToken` from the macOS Keychain once during setup and store it as a K8s Secret. The daemon uses it to obtain short-lived access tokens autonomously.

**Rationale:** The `refreshToken` in `~/.claude/credentials` (Keychain: `Claude Code-credentials`) is long-lived. The token endpoint `https://api.anthropic.com/token` supports `grant_type=refresh_token` with `token_endpoint_auth_method=none` (public client). This is a one-time setup step equivalent to "create an API key" for any other service — acceptable for a personal self-hosted tool.

**Alternative considered:** Mount the Keychain credentials file via a hostPath volume. Rejected: ties the pod to the macOS node, not portable, K8s anti-pattern.

### Probe for client_id at startup

**Decision:** On first token refresh attempt, try the grant without `client_id`. If the server rejects with a `400 invalid_client`, fall back to requiring `OAUTH_CLIENT_ID` as an env var.

**Rationale:** The `client_id` is hardcoded in the Claude Code binary and undocumented. For `auth_method=none` public clients many servers don't enforce it on refresh. Probing avoids requiring users to sniff network traffic for the common case.

**Fallback:** Document how to extract `client_id` via `mitmproxy` if the probe fails.

### Single Python process, asyncio, no sidecar

**Decision:** One container, one process. Token refresh, API polling, and Awtrix3 push all run in the same async loop.

**Rationale:** The workload is entirely I/O-bound and low-frequency (one poll per minute). A sidecar token-refresh agent would add complexity with no benefit at this scale.

### Awtrix3 `lifetime` field for self-cleaning (dynamic)

**Decision:** Every payload sets `lifetime` to `ceil(POLL_INTERVAL * 2.5)`, computed at runtime.

**Rationale:** If the daemon crashes or loses network, the app disappears from the Awtrix3 loop automatically rather than displaying stale data indefinitely. Hardcoding 150 s was wrong because a configurable `POLL_INTERVAL` of e.g. 300 s would cause the app to expire mid-cycle.

### Progress bar colour reflects worst-case metric

**Decision:** `progressC` is determined by `max(session_pct, weekly_pct)`, not session alone.

**Rationale:** A 5 h utilisation of 10% with a 7 d utilisation of 98% is still a high-urgency state. Using the higher of the two values ensures the colour always reflects the most constrained metric.

### HTTP health endpoint for liveness probe

**Decision:** The daemon exposes a minimal HTTP server on port 8080 (`GET /healthz`) alongside the async poll loop. Responds 200 while the loop is alive.

**Rationale:** Without a liveness probe, K8s cannot detect a hung asyncio loop. The pod stays `Running` while the display silently goes blank. A background thread running an HTTP server is the lightest pattern that gives K8s a kill signal without adding a sidecar.

### NetworkPolicy for egress restriction

**Decision:** A NetworkPolicy restricts pod egress to `api.anthropic.com:443` and the Awtrix3 IP on port 80. All other egress is denied.

**Rationale:** Good practice for a personal-infrastructure daemon. Limits blast radius if the image is compromised.

### Gitea Actions → Harbor, no base image publishing

**Decision:** Build `python:3.12-slim`-based image in Gitea Actions and push to `harbor.int.bourkey.dev/awtrix-claude/daemon`. No image is published to Docker Hub.

**Rationale:** Self-contained in the user's private infrastructure; no public registry account required.

## Risks / Trade-offs

- **`client_id` probe fails** → User must extract it via network sniffing. Mitigation: document the `mitmproxy` procedure clearly; provide `OAUTH_CLIENT_ID` env var override.
- **Refresh token revocation** → If the user revokes Claude Code access or re-authenticates, the stored refresh token becomes invalid. Mitigation: daemon logs a clear error; re-run the setup script.
- **Awtrix3 unreachable from cluster** → Display goes blank (lifetime expires). Mitigation: `lifetime` ensures no stale data; daemon logs connection errors.
- **1-token Haiku cost** → ~1 440 calls/day ≈ negligible at current pricing, but not zero. Mitigation: `POLL_INTERVAL` is configurable; default 60 s is reasonable.
- **`unified` headers absent with certain account types** → If the account doesn't have a Claude Code Pro subscription, the utilisation headers may be missing or zero. Mitigation: daemon displays `--` for missing values rather than erroring.
- **Refresh token rotation is in-memory only** → If the server rotates the refresh token and the pod then restarts, the daemon falls back to the original token from the Secret. The server likely still accepts it (the old token). Known limitation; document it. Mitigation: if it becomes a problem, the setup script can be re-run.
- **`anthropic-beta: oauth-2025-04-20` is a dated header** → When the beta graduates or the version changes, the endpoint may reject or silently ignore it. Mitigation: log the raw token response format at startup; if the header stops working it will manifest as a 401 cycle.
- **PKCE `code_verifier` on refresh** → Some providers require the original `code_verifier` on refresh for public-client PKCE flows. If the token endpoint returns `400 invalid_grant`, the probe should retry with `code_verifier`. Mitigation: treat `invalid_grant` as a distinct fallback step in the probe sequence.

## Open Questions

- **Does `grant_type=refresh_token` succeed without `client_id`?** — Resolve at implementation time by probing the token endpoint.
- **Does the refresh response include a new `refreshToken`?** — Standard OAuth rotation; assumed yes. If not, the stored token is permanent (simpler but less secure). Confirm during the token-refresh spike.
- **Does the token response use `expires_in` (seconds) or `expires_at` (Unix timestamp)?** — Log the full token response structure on first refresh to determine which field is present before implementing renewal logic.
