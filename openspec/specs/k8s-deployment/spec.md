## ADDED Requirements

### Requirement: Kubernetes manifests in awtrix-claude namespace
All Kubernetes resources SHALL target the `awtrix-claude` namespace. The repository SHALL include a Namespace manifest so the namespace can be created declaratively.

#### Scenario: Fresh cluster deployment
- **WHEN** `kubectl apply -k k8s/` is run against a cluster without the namespace
- **THEN** the Namespace, ConfigMap, Secret, Harbor pull secret, NetworkPolicy, and Deployment are all created successfully

### Requirement: Configuration via ConfigMap and Secret
Non-sensitive configuration (`AWTRIX_IP`, `AWTRIX_PORT`, `AWTRIX_APP_NAME`, `AWTRIX_ICON`, `POLL_INTERVAL`) SHALL be stored in a ConfigMap. Sensitive values (`OAUTH_REFRESH_TOKEN`, `OAUTH_CLIENT_ID`) SHALL be stored in a Secret. Both SHALL be injected into the container via `envFrom`.

#### Scenario: ConfigMap applied
- **WHEN** the ConfigMap is applied with a valid `AWTRIX_IP`
- **THEN** the daemon pod picks up the value without requiring a restart beyond normal rollout

#### Scenario: Secret applied
- **WHEN** the Secret is applied with `OAUTH_REFRESH_TOKEN`
- **THEN** the daemon pod can exchange the token without the value appearing in logs or container args

### Requirement: Deployment security hardening
The Deployment SHALL run as a non-root user (`runAsUser: 1000`), with a read-only root filesystem, and no privilege escalation.

#### Scenario: Pod security
- **WHEN** the Deployment is applied
- **THEN** the pod runs with `runAsNonRoot: true`, `readOnlyRootFilesystem: true`, and `allowPrivilegeEscalation: false`

### Requirement: Harbor image pull secret
The Deployment SHALL reference an `imagePullSecrets` entry pointing to a `kubernetes.io/dockerconfigjson` Secret that authenticates with `harbor.int.bourkey.dev`. The repository SHALL include a `k8s/harbor-pull-secret.yaml` template and the setup script SHALL create the secret from `HARBOR_USER` and `HARBOR_PASSWORD` environment variables.

#### Scenario: Harbor pull secret present
- **WHEN** the Harbor pull secret is created and referenced in the Deployment
- **THEN** pods can pull `harbor.int.bourkey.dev/awtrix-claude/daemon` without ImagePullBackOff errors

#### Scenario: Harbor pull secret absent
- **WHEN** the Deployment is applied without the pull secret
- **THEN** pods enter `ImagePullBackOff` immediately — the manifest should be self-documenting about this dependency

### Requirement: Liveness probe
The Deployment SHALL configure an HTTP liveness probe against the daemon's `/healthz` endpoint (port 8080) to allow K8s to restart the pod if the asyncio loop hangs.

#### Scenario: Healthy daemon
- **WHEN** the asyncio poll loop is running normally
- **THEN** `GET /healthz` returns HTTP 200 within 2 seconds

#### Scenario: Hung asyncio loop
- **WHEN** the loop is deadlocked and `/healthz` stops responding
- **THEN** K8s restarts the pod after the configured failure threshold

### Requirement: Resource limits
The container SHALL declare resource requests and limits appropriate for a Python process with httpx, asyncio, and TLS overhead.

#### Scenario: Resource constraints applied
- **WHEN** the Deployment is applied
- **THEN** the container has `requests: {cpu: 10m, memory: 64Mi}` and `limits: {cpu: 100m, memory: 128Mi}`

### Requirement: NetworkPolicy for egress restriction
A NetworkPolicy SHALL restrict the pod's egress to `api.anthropic.com` on port 443 and the Awtrix3 device on port 80. All other egress SHALL be denied.

#### Scenario: Allowed egress
- **WHEN** the pod sends a request to `api.anthropic.com:443` or the Awtrix3 IP on port 80
- **THEN** the connection succeeds

#### Scenario: Denied egress
- **WHEN** the pod attempts any other outbound connection
- **THEN** the connection is dropped by the NetworkPolicy

### Requirement: Gitea Actions CI/CD pipeline
The repository SHALL include a Gitea Actions workflow (`.gitea/workflows/build.yml`) that builds the Docker image on push to `main` and pushes it to `harbor.int.bourkey.dev/awtrix-claude/daemon` tagged with the git SHA and `latest`.

#### Scenario: Push to main branch
- **WHEN** a commit is pushed to the `main` branch
- **THEN** the workflow builds the image, tags it with the short git SHA and `latest`, and pushes both tags to Harbor

#### Scenario: Pull request
- **WHEN** a pull request is opened or updated
- **THEN** the workflow builds the image but does not push to the registry

### Requirement: Setup script for initial token extraction
The repository SHALL include a `setup.sh` script that reads the Claude Code OAuth refresh token from the macOS Keychain and creates the `claude-oauth` Secret in the `awtrix-claude` namespace.

#### Scenario: Successful setup
- **WHEN** `./setup.sh` is run on macOS with `kubectl` configured and the Keychain entry present
- **THEN** the Secret is created (or updated) in the cluster with the extracted `OAUTH_REFRESH_TOKEN`

#### Scenario: Keychain entry absent
- **WHEN** the Keychain entry `Claude Code-credentials` is not found
- **THEN** the script exits with a non-zero code and a human-readable error message
