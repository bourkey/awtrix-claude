# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Kubernetes daemon that polls the Anthropic API for Claude Code subscription usage data (rate-limit response headers) and pushes a live custom app to an Awtrix3 LED matrix display via its HTTP API. No firmware is written — Awtrix3 already has its own firmware.

## Directory structure

```
daemon/          Python source (poller.py, display.py, main.py)
k8s/             Kubernetes manifests (apply with kubectl apply -k k8s/)
.gitea/          Gitea Actions CI/CD workflows (CI on PRs, CD on push to main)
setup.sh         One-time setup: generates OAuth token + creates K8s secrets
Dockerfile       python:3.12-slim, non-root uid 1000, exposes :8080
```

## Environment variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Yes | — | Long-lived OAuth token from `claude setup-token` |
| `AWTRIX_IP` | Yes | — | Awtrix3 device IP address (numeric only, no hostnames) |
| `AWTRIX_PORT` | No | `80` | Awtrix3 HTTP port |
| `AWTRIX_APP_NAME` | No | `claude` | Awtrix3 custom app name |
| `AWTRIX_ICON` | No | — | LaMetric icon ID; browse at developer.lametric.com/icons |
| `POLL_INTERVAL` | No | `60` | Seconds between Anthropic API polls (minimum 30) |

## First-time setup

```bash
kubectl apply -f k8s/namespace.yaml   # create namespace first
./setup.sh                            # generates token, creates K8s secrets
# edit k8s/configmap.yaml — set AWTRIX_IP
kubectl apply -k k8s/
```

## Running locally (without K8s)

```bash
cd daemon
pip install -r requirements.txt
export CLAUDE_CODE_OAUTH_TOKEN="$(claude setup-token | tail -1)"
export AWTRIX_IP="192.168.1.100"
python main.py
```

## Token renewal

`CLAUDE_CODE_OAUTH_TOKEN` is valid for one year. To renew:

```bash
./setup.sh   # re-runs claude setup-token and updates the K8s secret
kubectl rollout restart deployment/awtrix-claude -n awtrix-claude
```

The daemon logs `event=api_401 hint='token expired — re-run: claude setup-token'` when the token needs renewal.

## CI/CD

- `.gitea/workflows/build.yml` — CI on PRs: builds the image (no push)
- `.gitea/workflows/deploy.yml` — CD on push to main: builds, pushes to Harbor, deploys via kustomize

Requires Gitea repo secrets `HARBOR_TOKEN`, `KUBE_CONFIG` and variable `HARBOR_USER`.

## Key API details

- Usage headers: `anthropic-ratelimit-unified-5h-utilization`, `anthropic-ratelimit-unified-7d-utilization` (float 0.0–1.0)
- Awtrix3 custom app endpoint: `POST http://<IP>/api/custom?name=<app>`; `lifetime` field removes the app if no update arrives
- Health endpoint: `GET http://localhost:8080/healthz` — 200 if last cycle was within `POLL_INTERVAL * 3` seconds, 503 otherwise
- **`anthropic-beta: oauth-2025-04-20` is a dated header.** If the beta graduates, the daemon will log a WARNING on any HTTP 400. Update the header in `poller.py` if needed.
