# Read-only server interface

All routes are relative to the operator-configured HTTPS origin. Each request
uses `Authorization: Bearer <desktop-read-only-key>`. The server must enforce
authentication, rate limits and bounded queries. No server implementation or
deployment configuration is included in this client repository.

- `GET /api/desktop/strategies?symbol=XAUUSD&page=1&search=...`
  returns `rows`, `total`, `page`, `page_size=50`. A row includes `batch`,
  `ordinal`, `candidate`, `clock`, `net`, `annual_return_pct` and other archived
  metrics. Supported catalogue symbols are XAUUSD, XAGUSD and BTCUSD.
- `GET /api/desktop/bars?symbol=XAUUSD&frame=M15&limit=1500&before=...`
  returns `bars`, `has_more`. A bar has numeric `time`, `open`, `high`, `low`,
  `close`, `volume`. Time is explicitly encoded broker-wall time, not UTC.
- `GET /api/desktop/trades?batch=...&ordinal=0&page=1&cost=base&markers=true`
  returns `trades` (50 per page), `total`, `page`, `metrics`, `details_retained`.
  Optional `markers` contains at most 5000 archived trades. Each trade has
  `entry_time`, `exit_time` (UTC), `entry`, `exit`, `direction` (1/-1), `volume`,
  `net`, and optional `stop`, `target`, `reason`. Cost is `base` or `stress`.

Clock identifiers `constant_minus_2h`, `constant_minus_3h` and
`ny_plus_7_hypothesis` define the archived mapping between broker-wall bars
and UTC trade stamps. Unsupported mappings must not fabricate trade markers.
An unavailable detail archive returns no trades and `details_retained=false`.
401/403 deny access, 429 requests backoff, and 5xx means data is unavailable.
