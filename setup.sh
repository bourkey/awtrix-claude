#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="awtrix-claude"
OAUTH_SECRET="claude-oauth"
HARBOR_SECRET="harbor-pull-secret"
HARBOR_REGISTRY="harbor.int.bourkey.dev"

die()  { echo "ERROR: $*" >&2; exit 1; }
info() { echo "==> $*"; }

# ---- pre-flight ----
command -v kubectl  >/dev/null 2>&1 || die "kubectl not found in PATH"
command -v security >/dev/null 2>&1 || die "'security' command not found — this script requires macOS"
command -v python3  >/dev/null 2>&1 || die "python3 not found in PATH"

kubectl cluster-info >/dev/null 2>&1 || die "kubectl cannot reach the cluster — check your kubeconfig"

kubectl get namespace "$NAMESPACE" >/dev/null 2>&1 || \
  die "Namespace '$NAMESPACE' not found. Create it first: kubectl apply -f k8s/namespace.yaml"

# ---- OAuth refresh token ----
info "Reading Claude Code credentials from macOS Keychain..."
CREDS_JSON=$(security find-generic-password -s "Claude Code-credentials" -a "$(whoami)" -w 2>/dev/null) || \
  die "Keychain entry 'Claude Code-credentials' not found. Ensure Claude Code is installed and logged in."

REFRESH_TOKEN=$(python3 -c '
import sys, json
try:
    d = json.loads(sys.stdin.read())
    print(d["claudeAiOauth"]["refreshToken"])
except (KeyError, json.JSONDecodeError) as e:
    sys.exit(f"Failed to parse credentials: {e}")
' <<<"$CREDS_JSON") || die "Could not extract refreshToken"

info "Creating/updating OAuth secret '$OAUTH_SECRET'..."
kubectl create secret generic "$OAUTH_SECRET" \
  --namespace="$NAMESPACE" \
  --from-literal=OAUTH_REFRESH_TOKEN="$REFRESH_TOKEN" \
  --from-literal=OAUTH_CLIENT_ID="" \
  --dry-run=client -o yaml | kubectl apply -f -

# ---- Harbor pull secret ----
info "Harbor registry credentials"
read -rp  "Harbor username: " HARBOR_USER
read -rsp "Harbor password: " HARBOR_PASSWORD
echo

info "Creating/updating Harbor pull secret '$HARBOR_SECRET'..."
kubectl create secret docker-registry "$HARBOR_SECRET" \
  --namespace="$NAMESPACE" \
  --docker-server="$HARBOR_REGISTRY" \
  --docker-username="$HARBOR_USER" \
  --docker-password="$HARBOR_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -

info "Done."
info "Next steps:"
info "  1. Edit k8s/configmap.yaml — set AWTRIX_IP to your Awtrix3's address"
info "  2. kubectl apply -k k8s/"
