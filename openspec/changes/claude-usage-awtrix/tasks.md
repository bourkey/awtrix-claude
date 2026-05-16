## 1. Project Scaffold

- [x] 1.1 Create `daemon/`, `k8s/`, `.gitea/workflows/` directory structure and add `.gitignore`
- [x] 1.2 Create `daemon/requirements.txt` with `httpx` pinned
- [x] 1.3 Create `Dockerfile` using `python:3.12-slim`, non-root user (uid 1000), copy daemon source

## 2. OAuth Token Refresh

- [x] 2.1 Implement `token.py` module: read `OAUTH_REFRESH_TOKEN` from env, POST to `https://api.anthropic.com/token` with `grant_type=refresh_token`
- [x] 2.2 Add probe logic: first attempt without `client_id`; on HTTP 400 `invalid_client` retry with `OAUTH_CLIENT_ID` env var; exit cleanly if both fail
- [x] 2.3 On first successful refresh, log the response keys (not values) at INFO level to reveal `expires_in` vs `expires_at` format
- [x] 2.4 Handle token expiry: support both `expires_in` (seconds) and `expires_at` (Unix timestamp) formats; refresh when fewer than 60 seconds remain
- [x] 2.5 Handle refresh token rotation: store new `refresh_token` from response in memory for subsequent refreshes
- [x] 2.6 Add PKCE fallback: on `400 invalid_grant`, retry once with `code_verifier`; log fatal and exit if retry also fails

## 3. Anthropic Usage Polling

- [x] 3.1 Implement `poller.py` module: POST minimal Haiku message with correct OAuth headers (`anthropic-version`, `anthropic-beta`, `Authorization`)
- [x] 3.2 Extract `anthropic-ratelimit-unified-5h-utilization` and `anthropic-ratelimit-unified-7d-utilization` headers; return `None` for absent headers
- [x] 3.3 Handle 401 response: trigger token refresh then retry once before logging error
- [x] 3.4 Handle other API errors: log status code and skip cycle
- [x] 3.5 Log WARNING with full response status and body if API returns 400 (possible beta header deprecation)

## 4. Awtrix3 Display Push

- [x] 4.1 Implement `display.py` module: build JSON payload with `text`, `progress`, `progressC`, `progressBC`, `duration`, `lifetime`
- [x] 4.2 Implement colour selection: use `max(session_pct, weekly_pct)` for threshold; green/yellow/orange/red at 60/80/95%
- [x] 4.3 Compute `lifetime = ceil(POLL_INTERVAL * 2.5)` dynamically at payload build time
- [x] 4.4 Format text as `5h:<N>% 7d:<M>%`; substitute `--` for `None` values
- [x] 4.5 Conditionally include `icon` field only when `AWTRIX_ICON` env var is set
- [x] 4.6 POST to `http://<AWTRIX_IP>:<AWTRIX_PORT>/api/custom?name=<AWTRIX_APP_NAME>`; log errors without crashing

## 5. Main Loop

- [x] 5.1 Implement `main.py`: validate required env vars (`OAUTH_REFRESH_TOKEN`, `AWTRIX_IP`) at startup; exit with code 1 and clear message if missing
- [x] 5.2 Wire the async poll loop: refresh token if needed → poll Anthropic → push to Awtrix3 → sleep `POLL_INTERVAL`; isolate each phase so failures skip the cycle, not the process
- [x] 5.3 Handle `SIGTERM`/`SIGINT` gracefully: complete in-flight request up to its timeout, then exit with code 0
- [x] 5.4 Implement background HTTP health server on port 8080: `GET /healthz` returns 200 while loop is live, 503 if no cycle completed within `POLL_INTERVAL * 3` seconds
- [x] 5.5 Implement structured JSON logging: every log line includes `timestamp`, `level`, `event`; cycle success includes `session_pct` and `weekly_pct`

## 6. Kubernetes Manifests

- [x] 6.1 Create `k8s/namespace.yaml` for `awtrix-claude` namespace
- [x] 6.2 Create `k8s/configmap.yaml` with `AWTRIX_IP`, `AWTRIX_PORT`, `AWTRIX_APP_NAME`, `AWTRIX_ICON`, `POLL_INTERVAL`
- [x] 6.3 Create `k8s/secret.yaml` as a template (placeholder values) for `OAUTH_REFRESH_TOKEN` and `OAUTH_CLIENT_ID`
- [x] 6.4 Create `k8s/harbor-pull-secret.yaml` template (`kubernetes.io/dockerconfigjson`) for `harbor.int.bourkey.dev` authentication
- [x] 6.5 Create `k8s/deployment.yaml`: single replica, `envFrom` both ConfigMap and Secret, `imagePullSecrets` referencing the Harbor pull secret, resource limits (`requests: {cpu: 10m, memory: 64Mi}`, `limits: {cpu: 100m, memory: 128Mi}`), security context (non-root, read-only FS, no privilege escalation), liveness probe `GET /healthz:8080`
- [x] 6.6 Create `k8s/networkpolicy.yaml`: allow egress to `api.anthropic.com:443` and Awtrix3 IP on port 80; deny all other egress
- [x] 6.7 Create `k8s/kustomization.yaml` referencing all manifests

## 7. CI/CD

- [x] 7.1 Create `.gitea/workflows/build.yml`: trigger on push to `main` and PRs; build image; push `harbor.int.bourkey.dev/awtrix-claude/daemon:<sha>` and `:latest` on `main` only
- [x] 7.2 Document required Gitea repository secrets: `HARBOR_USER`, `HARBOR_PASSWORD`

## 8. Setup Script

- [x] 8.1 Create `setup.sh`: read refresh token from macOS Keychain (`security find-generic-password`), parse `claudeAiOauth.refreshToken` from JSON, create/update `claude-oauth` K8s Secret in `awtrix-claude` namespace
- [x] 8.2 Add Harbor pull secret creation to `setup.sh`: prompt for `HARBOR_USER` and `HARBOR_PASSWORD`, create `harbor-pull-secret` via `kubectl create secret docker-registry`
- [x] 8.3 Add error handling: exit with clear message if Keychain entry absent, `kubectl` not configured, or namespace doesn't exist

## 9. CLAUDE.md

- [x] 9.1 Write `CLAUDE.md` covering project purpose, directory structure, env vars, OAuth `client_id` discovery procedure (`mitmproxy` fallback), local run instructions, and known limitations (in-memory refresh token rotation, beta header versioning)
