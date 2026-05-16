## ADDED Requirements

### Requirement: Minimal API call to extract rate-limit headers
The daemon SHALL obtain usage data by posting a minimal message (`max_tokens: 1`, model `claude-haiku-4-5-20251001`, content `"hi"`) to `https://api.anthropic.com/v1/messages` using the OAuth access token, then reading the response headers.

#### Scenario: Successful poll
- **WHEN** the API responds with any HTTP 2xx status
- **THEN** the daemon extracts `anthropic-ratelimit-unified-5h-utilization` and `anthropic-ratelimit-unified-7d-utilization` headers and converts them to integer percentages (multiply float by 100, round)

#### Scenario: Header absent
- **WHEN** a utilisation header is missing from the response
- **THEN** the daemon treats the value as `None` and the display shows `--` for that metric

#### Scenario: API returns 401
- **WHEN** the API responds with HTTP 401
- **THEN** the daemon immediately attempts a token refresh and retries the poll once before logging an error

#### Scenario: API returns non-401 error
- **WHEN** the API responds with HTTP 4xx or 5xx (other than 401)
- **THEN** the daemon logs the status code, skips this poll cycle, and retries on the next scheduled interval

### Requirement: Configurable poll interval
The daemon SHALL read `POLL_INTERVAL` from the environment (integer seconds, default `60`) and sleep that duration between poll cycles.

#### Scenario: Default interval
- **WHEN** `POLL_INTERVAL` is not set
- **THEN** the daemon polls every 60 seconds

#### Scenario: Custom interval
- **WHEN** `POLL_INTERVAL` is set to a positive integer
- **THEN** the daemon uses that value as the sleep duration between polls

### Requirement: Required API headers
The daemon SHALL include `anthropic-version: 2023-06-01`, `anthropic-beta: oauth-2025-04-20`, and `Authorization: Bearer <access_token>` on every API request.

#### Scenario: Correct headers sent
- **WHEN** the daemon makes an API call
- **THEN** all three required headers are present in the request

### Requirement: Beta header deprecation detection
The daemon SHALL log a warning if the API response suggests the beta header is no longer active (e.g., unexpected 400 or missing `anthropic-beta` echo in response headers).

#### Scenario: Beta header appears inactive
- **WHEN** the API returns HTTP 400 with an error referencing the beta version, or the response omits expected beta-gated fields
- **THEN** the daemon logs a WARNING containing the full response status and body for operator review
