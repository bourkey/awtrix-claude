# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Kubernetes daemon that polls the Anthropic API for Claude Code subscription usage data (rate-limit response headers) and pushes a live custom app to an Awtrix3 LED matrix display via its HTTP API. No firmware is written — Awtrix3 already has its own firmware.

## Directory structure

```
daemon/          Python source (token.py, poller.py, display.py, main.py)
k8s/             Kubernetes manifests (apply with kubectl apply -k k8s/)
.gitea/          Gitea Actions CI/CD workflow
setup.sh         One-time setup: extracts OAuth token + creates K8s secrets
Dockerfile       python:3.12-slim, non-root uid 1000, exposes :8080
```

## Environment variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `OAUTH_REFRESH_TOKEN` | Yes | — | Claude Code OAuth refresh token (from Keychain via setup.sh) |
| `AWTRIX_IP` | Yes | — | Awtrix3 device IP address |
| `OAUTH_CLIENT_ID` | No | — | Set only if token refresh fails with `invalid_client` (see below) |
| `AWTRIX_PORT` | No | `80` | Awtrix3 HTTP port |
| `AWTRIX_APP_NAME` | No | `claude` | Awtrix3 custom app name |
| `AWTRIX_ICON` | No | — | LaMetric icon ID; browse at developer.lametric.com/icons |
| `POLL_INTERVAL` | No | `60` | Seconds between Anthropic API polls |

## First-time setup

```bash
kubectl apply -f k8s/namespace.yaml   # create namespace first
./setup.sh                            # extracts token from Keychain, creates K8s secrets
# edit k8s/configmap.yaml — set AWTRIX_IP
kubectl apply -k k8s/
```

## Running locally (without K8s)

```bash
cd daemon
pip install -r requirements.txt
export OAUTH_REFRESH_TOKEN="$(security find-generic-password -s 'Claude Code-credentials' -a "$(whoami)" -w | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['claudeAiOauth']['refreshToken'])")"
export AWTRIX_IP="192.168.1.100"
python main.py
```

## CI/CD

Gitea Actions (`.gitea/workflows/build.yml`) builds on every push and PR. Pushes to `harbor.int.bourkey.dev/awtrix-claude/daemon:<sha>` and `:latest` only on `main`. Requires repository secrets `HARBOR_USER` and `HARBOR_PASSWORD`.

## OAuth `client_id` discovery

The `client_id` Claude Code uses is hardcoded in its binary. Most OAuth servers accept the refresh token grant without it (`OAUTH_CLIENT_ID` left empty). If the daemon exits with `invalid_client`:

1. Install mitmproxy: `brew install mitmproxy`
2. `mitmproxy --mode transparent` and route Claude Code traffic through it
3. Look for a POST to `api.anthropic.com/token` — the `client_id` field is in the request body
4. Set `OAUTH_CLIENT_ID` in the `claude-oauth` K8s Secret

## Known limitations

- **Refresh token rotation is in-memory only.** If the server issues a new refresh token and the pod restarts before the next poll, the daemon falls back to the original token from the Secret. The server likely still accepts it; if not, re-run `setup.sh`.
- **`anthropic-beta: oauth-2025-04-20` is a dated header.** If the beta graduates, the daemon will log a WARNING on any HTTP 400 response. Update the header in `poller.py` if needed.

## Key API details

- Anthropic token endpoint: `https://api.anthropic.com/token` (`grant_type=refresh_token`, `auth_method=none`)
- Usage headers: `anthropic-ratelimit-unified-5h-utilization`, `anthropic-ratelimit-unified-7d-utilization` (float 0.0–1.0)
- Awtrix3 custom app endpoint: `POST http://<IP>/api/custom?name=<app>`; `lifetime` field removes the app if no update arrives
- Health endpoint: `GET http://localhost:8080/healthz` — 200 if last cycle was within `POLL_INTERVAL * 3` seconds, 503 otherwise
