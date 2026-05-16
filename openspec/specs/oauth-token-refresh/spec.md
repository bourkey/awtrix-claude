## ADDED Requirements

### Requirement: Refresh token stored as Kubernetes Secret
The daemon SHALL read its OAuth refresh token exclusively from the `OAUTH_REFRESH_TOKEN` environment variable, which is injected from a K8s Secret. The daemon SHALL NOT read from the filesystem or macOS Keychain at runtime.

#### Scenario: Token present at startup
- **WHEN** the `OAUTH_REFRESH_TOKEN` env var is set and non-empty
- **THEN** the daemon proceeds to token exchange without error

#### Scenario: Token missing at startup
- **WHEN** the `OAUTH_REFRESH_TOKEN` env var is absent or empty
- **THEN** the daemon logs a clear error message and exits with a non-zero code

### Requirement: Access token obtained via refresh grant
The daemon SHALL exchange the refresh token for an access token by posting to `https://api.anthropic.com/token` with `grant_type=refresh_token`.

#### Scenario: Successful token exchange without client_id
- **WHEN** the token endpoint accepts the refresh grant without a `client_id` parameter
- **THEN** the daemon extracts `access_token` (and `refresh_token` if rotated) from the response and proceeds

#### Scenario: Token exchange requires client_id
- **WHEN** the token endpoint returns HTTP 400 on a request without `client_id`
- **THEN** the daemon retries the request including the value of `OAUTH_CLIENT_ID` env var; if that env var is also absent, it logs a clear error and exits

#### Scenario: Token endpoint unreachable
- **WHEN** the token endpoint returns a network error or HTTP 5xx
- **THEN** the daemon retries with exponential backoff (1 s, 2 s, 4 s … up to 60 s) and logs each failure

### Requirement: Refresh token rotation
The daemon SHALL update its in-memory refresh token whenever the token endpoint returns a new `refresh_token` in the response.

#### Scenario: Server rotates refresh token
- **WHEN** the token response includes a `refresh_token` field
- **THEN** the daemon stores the new value in memory and uses it for all subsequent refresh attempts during the process lifetime

#### Scenario: Server does not rotate refresh token
- **WHEN** the token response does not include a `refresh_token` field
- **THEN** the daemon continues using the original token from `OAUTH_REFRESH_TOKEN`

### Requirement: Token expiry field discovery
On first successful token refresh the daemon SHALL log the complete set of keys returned in the token response (without logging values) so the operator can determine whether expiry is expressed as `expires_in` (integer seconds) or `expires_at` (Unix timestamp).

#### Scenario: Response logged at startup
- **WHEN** the first token exchange succeeds
- **THEN** the daemon logs the response keys at INFO level (e.g., `token response keys: access_token, refresh_token, expires_in, token_type`)

### Requirement: Proactive access token renewal
The daemon SHALL refresh the access token before it expires rather than waiting for an API 401. It SHALL handle both `expires_in` (seconds until expiry) and `expires_at` (absolute Unix timestamp) formats.

#### Scenario: Token nearing expiry via expires_in
- **WHEN** the token response contains `expires_in` and fewer than 60 seconds remain
- **THEN** the daemon refreshes the access token before the next poll cycle

#### Scenario: Token nearing expiry via expires_at
- **WHEN** the token response contains `expires_at` and the current time is within 60 seconds of that timestamp
- **THEN** the daemon refreshes the access token before the next poll cycle

### Requirement: PKCE code_verifier fallback on invalid_grant
If the token endpoint returns `400 invalid_grant`, the daemon SHALL retry the refresh request once with a `code_verifier` parameter before treating the error as fatal.

#### Scenario: Server requires code_verifier
- **WHEN** the token endpoint returns `400 invalid_grant` on a refresh attempt without `code_verifier`
- **THEN** the daemon logs a warning and retries with `code_verifier` included; if the retry also fails, it logs a fatal error and exits
