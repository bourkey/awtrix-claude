## Why

Claude Code usage limits are invisible during a session — you only discover you're close to the cap when responses start degrading. A persistent ambient display on an Awtrix3 LED matrix gives real-time visibility of 5-hour and 7-day utilisation without any screen switching or CLI polling.

## What Changes

- New containerised Python daemon that polls the Anthropic API for rate-limit headers and pushes a custom app to an Awtrix3 display via its HTTP API
- Kubernetes Deployment manifest, ConfigMap, and Secret template for self-hosted cluster deployment
- Gitea Actions CI/CD pipeline to build and push the container image to a private Harbor registry
- One-time setup script that extracts the Claude Code OAuth refresh token from macOS Keychain and stores it as a Kubernetes Secret

## Capabilities

### New Capabilities

- `oauth-token-refresh`: Headless OAuth token lifecycle management — stores the Claude Code refresh token in a K8s Secret, exchanges it for a short-lived access token via `https://api.anthropic.com/token`, and rotates both tokens automatically on each refresh cycle
- `anthropic-usage-polling`: Polls `api.anthropic.com/v1/messages` (1-token Haiku, ~free) and extracts `anthropic-ratelimit-unified-5h-utilization` and `anthropic-ratelimit-unified-7d-utilization` response headers to derive session and weekly usage percentages
- `awtrix-display`: Pushes a custom app payload to the Awtrix3 HTTP API (`POST /api/custom?name=claude`) with scrolling text (`5h:45% 7d:28%`), a colour-coded progress bar (green → yellow → orange → red), and a configurable icon; uses `lifetime` so the app expires if the daemon stops
- `k8s-deployment`: Kubernetes manifests (Namespace, Deployment, ConfigMap, Secret, Harbor pull secret, NetworkPolicy) for the `awtrix-claude` namespace, plus a Gitea Actions workflow that builds and pushes to `harbor.int.bourkey.dev`
- `main-loop`: Startup validation, per-cycle error isolation, graceful shutdown, and HTTP health endpoint for K8s liveness probing

### Modified Capabilities

## Impact

- New repository with no existing code — greenfield
- Runtime dependencies: `httpx` (HTTP client); no BLE stack required
- Requires one outbound call to `api.anthropic.com` every 60 seconds (~1 440 Haiku calls/day, negligible cost)
- Awtrix3 must be reachable from the K8s cluster on its local IP over HTTP port 80
- `client_id` for the OAuth refresh grant is undocumented — implementation includes a probe to determine whether the endpoint accepts the grant without it, with a fallback to sniffing Claude Code's network traffic
