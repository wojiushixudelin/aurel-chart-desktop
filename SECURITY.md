# Security and privacy

The client connects only to the HTTPS server explicitly configured by its user.
It sends a user-supplied bearer credential and read-only chart/strategy/trade
queries to that endpoint. It sends no analytics or telemetry. It has no automatic
updater, inbound listener, VPN functionality or trading control endpoints.

Certificate validation remains enabled. Requests do not follow redirects and
do not consult proxy/PAC environment settings. Credentials and the configured
server are stored under the current user's local application directory, encrypted
with Windows DPAPI. Use a dedicated read-only server credential. Do not enter
an account password or a key with trading permissions.

Chart history and trade markers are bounded in memory; they are not an
execution-authorizing data source. Quote freshness cannot be inferred from
a successful HTTPS response alone. The UI identifies the latest cached bar.

Please report security problems via the repository's private vulnerability
reporting feature, if enabled, or contact the maintainer before disclosing
credentials or server details in a public issue.
