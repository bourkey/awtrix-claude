# awtrix-claude

![Claude Code usage displayed on an Awtrix3 LED matrix](usage.gif)

Displays your [Claude Code](https://claude.ai/code) subscription usage on an [Awtrix3](https://blueforcer.github.io/awtrix3/) LED matrix. Polls the Anthropic API every 60 seconds and pushes your 5-hour and 7-day rate-limit utilisation as a custom app with a colour-coded progress bar.

## Requirements

- [Awtrix3](https://blueforcer.github.io/awtrix3/) device on your local network
- [Claude Code](https://claude.ai/code) (Pro or Max subscription)
- `claude` CLI installed and signed in

## Quickstart

### 1. Get a long-lived token

```bash
claude setup-token
```

Copy the token it prints — you'll use it as `CLAUDE_CODE_OAUTH_TOKEN`.

### 2. Run locally

```bash
cd daemon
pip install -r requirements.txt
export CLAUDE_CODE_OAUTH_TOKEN="<your token>"
export AWTRIX_IP="192.168.1.100"   # your Awtrix3's IP
python main.py
```

### 3. Run with Docker

```bash
docker run \
  -e CLAUDE_CODE_OAUTH_TOKEN="<your token>" \
  -e AWTRIX_IP="192.168.1.100" \
  your-registry/awtrix-claude/daemon:latest
```

### 4. Run on Kubernetes

```bash
kubectl apply -f k8s/namespace.yaml
./setup.sh                          # creates secrets interactively
# edit k8s/configmap.yaml — set AWTRIX_IP and review other values
# edit k8s/deployment.yaml — set the image to your registry path
kubectl apply -k k8s/
```

## Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | Yes | — | Long-lived token from `claude setup-token` |
| `AWTRIX_IP` | Yes | — | Awtrix3 device IP (numeric only) |
| `AWTRIX_PORT` | No | `80` | Awtrix3 HTTP port |
| `AWTRIX_APP_NAME` | No | `claude` | Awtrix3 custom app name |
| `AWTRIX_ICON` | No | — | LaMetric icon ID — browse at [developer.lametric.com/icons](https://developer.lametric.com/icons) |
| `POLL_INTERVAL` | No | `60` | Seconds between polls (minimum 30) |

## Building

```bash
docker buildx build --platform linux/amd64 \
  --tag your-registry/awtrix-claude/daemon:latest \
  --push .
```

To deploy a pinned SHA to Kubernetes:

```bash
TAG=$(git rev-parse --short HEAD)
docker buildx build --platform linux/amd64 \
  --tag your-registry/awtrix-claude/daemon:$TAG \
  --push .

# update the image reference and apply
BUILD_DIR=$(mktemp -d)
cp -r k8s/. "$BUILD_DIR/"
cd "$BUILD_DIR"
kustomize edit set image your-registry/awtrix-claude/daemon:$TAG
kubectl apply -k .
```

## Token renewal

`CLAUDE_CODE_OAUTH_TOKEN` is valid for one year. To renew:

```bash
./setup.sh
kubectl rollout restart deployment/awtrix-claude -n awtrix-claude
```

The daemon logs `event=api_401 hint='token expired — re-run: claude setup-token'` when the token needs renewal.

## Health check

The daemon exposes `GET /healthz` on port 8080. Returns `200 ok` if a cycle completed within `POLL_INTERVAL * 3` seconds, `503 stalled` otherwise.

## License

MIT — see [LICENSE](LICENSE)
