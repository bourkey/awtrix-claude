## ADDED Requirements

### Requirement: Startup validation
At startup the daemon SHALL validate all required environment variables before doing any network I/O, and exit with a non-zero code and a descriptive message if any are missing.

#### Scenario: All required vars present
- **WHEN** `OAUTH_REFRESH_TOKEN` and `AWTRIX_IP` are set and non-empty
- **THEN** the daemon proceeds to the token exchange phase

#### Scenario: Required var missing
- **WHEN** `OAUTH_REFRESH_TOKEN` or `AWTRIX_IP` is absent or empty
- **THEN** the daemon prints `FATAL: missing required env var <NAME>` to stderr and exits with code 1

### Requirement: Per-cycle error isolation
Each poll cycle SHALL be isolated so that a failure in one sub-system (token refresh, Anthropic poll, Awtrix3 push) does not terminate the daemon or affect the next cycle.

#### Scenario: Anthropic poll fails, push skipped
- **WHEN** the Anthropic API call fails in a given cycle
- **THEN** the daemon logs the error, skips the Awtrix3 push for that cycle, and sleeps until the next interval

#### Scenario: Awtrix3 push fails, loop continues
- **WHEN** the Awtrix3 HTTP request fails in a given cycle
- **THEN** the daemon logs the error and continues to the next poll cycle without exiting

#### Scenario: Token refresh fails, cycle skipped
- **WHEN** the access token is expired and the refresh attempt fails
- **THEN** the daemon logs the error, skips the entire cycle (no API call, no display push), and retries the token refresh on the next interval

### Requirement: Graceful shutdown on SIGTERM and SIGINT
The daemon SHALL catch `SIGTERM` and `SIGINT`, complete any in-progress network call up to its timeout, and exit cleanly.

#### Scenario: SIGTERM received mid-sleep
- **WHEN** `SIGTERM` is sent while the daemon is sleeping between poll cycles
- **THEN** the daemon exits within 2 seconds with code 0

#### Scenario: SIGTERM received mid-request
- **WHEN** `SIGTERM` is sent while an HTTP request is in flight
- **THEN** the daemon allows the request to complete or timeout, then exits with code 0

### Requirement: HTTP health endpoint
The daemon SHALL run a minimal HTTP server on port 8080 that responds `200 OK` to `GET /healthz` while the poll loop is alive.

#### Scenario: Loop healthy
- **WHEN** the asyncio poll loop has completed at least one cycle within the last `POLL_INTERVAL * 3` seconds
- **THEN** `GET /healthz` returns HTTP 200

#### Scenario: Loop stalled
- **WHEN** the health endpoint detects no cycle completion within `POLL_INTERVAL * 3` seconds
- **THEN** `GET /healthz` returns HTTP 503

### Requirement: Structured log output
The daemon SHALL emit structured (JSON-formatted) log lines to stdout so that log aggregators can parse fields without regex.

#### Scenario: Successful cycle logged
- **WHEN** a poll cycle completes successfully
- **THEN** a JSON log line is emitted containing at minimum `timestamp`, `level`, `event`, `session_pct`, and `weekly_pct`

#### Scenario: Error logged
- **WHEN** any sub-system raises an exception
- **THEN** a JSON log line is emitted containing `timestamp`, `level: "error"`, `event`, and `error` fields
