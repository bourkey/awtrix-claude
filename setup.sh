#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="awtrix-claude"
OAUTH_SECRET="claude-oauth"
HARBOR_SECRET="harbor-pull-secret"
HARBOR_REGISTRY="harbor.int.bourkey.dev"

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
OAUTH_TOKEN=$(claude setup-token 2>/dev/null | tail -1) || \
  die "Failed to generate OAuth token — ensure Claude Code is installed and you have a Pro/Max/Teams/Enterprise subscription"

[ -n "$OAUTH_TOKEN" ] || die "claude setup-token produced no output"

info "Creating/updating OAuth secret '$OAUTH_SECRET'..."
kubectl create secret generic "$OAUTH_SECRET" \
  --namespace="$NAMESPACE" \
  --from-literal=CLAUDE_CODE_OAUTH_TOKEN="$OAUTH_TOKEN" \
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
