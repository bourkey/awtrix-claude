## ADDED Requirements

### Requirement: Custom app pushed after every successful poll
After each successful Anthropic API poll the daemon SHALL push a custom app payload to `http://<AWTRIX_IP>:<AWTRIX_PORT>/api/custom?name=<AWTRIX_APP_NAME>` via HTTP POST with a JSON body.

#### Scenario: Successful push
- **WHEN** the Awtrix3 device responds with HTTP 2xx
- **THEN** the daemon logs the push as successful and waits for the next poll interval

#### Scenario: Awtrix3 unreachable
- **WHEN** the HTTP request to the Awtrix3 times out or returns a connection error
- **THEN** the daemon logs the error and continues to the next poll cycle without crashing

### Requirement: Display content format
The payload SHALL contain scrolling text showing both metrics, a progress bar representing the 5-hour session utilisation, and a colour that reflects urgency.

#### Scenario: Both metrics available
- **WHEN** both `5h` and `7d` utilisation values are present
- **THEN** the payload text is `5h:<N>% 7d:<M>%` where N and M are integer percentages

#### Scenario: A metric is unavailable
- **WHEN** a utilisation header was absent from the API response
- **THEN** the corresponding value in the text is `--` (e.g. `5h:-- 7d:28%`)

### Requirement: Progress bar colour reflects worst-case utilisation
The progress bar colour (`progressC`) SHALL be determined by `max(session_pct, weekly_pct)` so that a critically high weekly value is visible even when the current session is low.

#### Scenario: Low utilisation (0–59%)
- **WHEN** `max(session_pct, weekly_pct)` is below 60
- **THEN** `progressC` is `#00FF00` (green)

#### Scenario: Moderate utilisation (60–79%)
- **WHEN** `max(session_pct, weekly_pct)` is 60–79
- **THEN** `progressC` is `#FFFF00` (yellow)

#### Scenario: High utilisation (80–94%)
- **WHEN** `max(session_pct, weekly_pct)` is 80–94
- **THEN** `progressC` is `#FF8800` (orange)

#### Scenario: Critical utilisation (95–100%)
- **WHEN** `max(session_pct, weekly_pct)` is 95 or above
- **THEN** `progressC` is `#FF0000` (red)

### Requirement: App auto-expires when daemon stops
Every payload SHALL include a `lifetime` value computed as `ceil(POLL_INTERVAL * 2.5)` so the Awtrix3 removes the app from its loop if no update arrives within 2.5 poll cycles.

#### Scenario: Daemon stops unexpectedly (default interval)
- **WHEN** `POLL_INTERVAL` is 60 and no update is pushed for 150 seconds
- **THEN** the Awtrix3 removes the custom app automatically

#### Scenario: Non-default poll interval
- **WHEN** `POLL_INTERVAL` is set to 300
- **THEN** `lifetime` is 750 (not 150), ensuring the app does not expire mid-cycle

### Requirement: Configurable display parameters
The daemon SHALL read `AWTRIX_IP` (required), `AWTRIX_PORT` (default `80`), `AWTRIX_APP_NAME` (default `claude`), and `AWTRIX_ICON` (optional) from environment variables.

#### Scenario: AWTRIX_IP missing
- **WHEN** `AWTRIX_IP` is not set
- **THEN** the daemon logs an error and exits with a non-zero code at startup

#### Scenario: Icon configured
- **WHEN** `AWTRIX_ICON` is set to a non-empty string
- **THEN** the payload includes `"icon": "<value>"`

#### Scenario: Icon not configured
- **WHEN** `AWTRIX_ICON` is absent or empty
- **THEN** the payload omits the `icon` field entirely
