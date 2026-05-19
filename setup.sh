#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="awtrix-claude"
OAUTH_SECRET="claude-oauth"
REGISTRY_SECRET="registry-pull-secret"

die()  { echo "ERROR: $*" >&2; exit 1; }
info() { echo "==> $*"; }

# ---- pre-flight ----
command -v kubectl >/dev/null 2>&1 || die "kubectl not found in PATH"
command -v claude  >/dev/null 2>&1 || die "claude not found in PATH — install Claude Code first"

kubectl cluster-info >/dev/null 2>&1 || die "kubectl cannot reach the cluster — check your kubeconfig"

kubectl get namespace "$NAMESPACE" >/dev/null 2>&1 || \
  die "Namespace '$NAMESPACE' not found. Create it first: kubectl apply -f k8s/namespace.yaml"

# ---- OAuth token ----
info "Generating a long-lived OAuth token via 'claude setup-token'..."
info "(A browser window will open to authorise the token)"
info "Run the following command in your terminal, copy the token it prints, then paste it here:"
info "  claude setup-token"
echo ""
read -rp "Paste token: " OAUTH_TOKEN
OAUTH_TOKEN="${OAUTH_TOKEN//[$'\t\r\n ']}"  # strip whitespace

[ -n "$OAUTH_TOKEN" ] || die "no token provided"

info "Creating/updating OAuth secret '$OAUTH_SECRET'..."
kubectl create secret generic "$OAUTH_SECRET" \
  --namespace="$NAMESPACE" \
  --from-literal=CLAUDE_CODE_OAUTH_TOKEN="$OAUTH_TOKEN" \
  --dry-run=client -o yaml | kubectl apply -f -

# ---- Registry pull secret ----
info "Container registry credentials"
read -rp  "Registry server (e.g. ghcr.io): " REGISTRY_SERVER
read -rp  "Registry username: " REGISTRY_USER
read -rsp "Registry password/token: " REGISTRY_PASSWORD
echo

info "Creating/updating registry pull secret '$REGISTRY_SECRET'..."
kubectl create secret docker-registry "$REGISTRY_SECRET" \
  --namespace="$NAMESPACE" \
  --docker-server="$REGISTRY_SERVER" \
  --docker-username="$REGISTRY_USER" \
  --docker-password="$REGISTRY_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -

info "Done."
info "Next steps:"
info "  1. Edit k8s/configmap.yaml — set AWTRIX_IP to your Awtrix3's address"
info "  2. Edit k8s/deployment.yaml — set the image to your registry path"
info "  3. kubectl apply -k k8s/"
