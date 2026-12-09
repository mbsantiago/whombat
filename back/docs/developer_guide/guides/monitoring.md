# Monitoring Errors and Queries

Whombat has two optional monitoring tools. Both are **off by default**, so
SQLite and local installs are not affected unless you turn them on.

- [Sentry](#sentry) reports errors and performance traces to a dashboard. It
  suits live deployments, for example one running on PostgreSQL.
- [Local query logging](#local-query-logging) logs database query statistics
  to the Whombat logs. It needs no account and sends nothing anywhere.

## Sentry

Sentry shows unhandled errors with stack traces, slow requests, and the
database queries inside each request.

1. Create a project in Sentry (or your self-hosted Sentry) and copy its DSN.
2. Make sure the `sentry` extra is installed. It installs Sentry SDK 3. The
   Docker image already has it. Otherwise run `pip install whombat[sentry]`.
3. Set the DSN before starting Whombat. With Docker Compose, add it to your
   `.env` file:

```bash
WHOMBAT_SENTRY_DSN=https://<key>@<org>.ingest.sentry.io/<project>
WHOMBAT_SENTRY_ENVIRONMENT=production
```

| Setting                     | Default | Meaning                                                          |
| --------------------------- | ------- | ---------------------------------------------------------------- |
| `sentry_dsn`                | unset   | Turns Sentry on when set. Leave unset to keep it off.            |
| `sentry_environment`        | unset   | Environment name shown in Sentry, such as `production`.          |
| `sentry_traces_sample_rate` | `0.1`   | Fraction of requests traced, from `0` (none) to `1` (all).       |

Errors are always reported once a DSN is set. Tracing is what shows slow
requests and slow queries, so raise the sample rate while investigating and
lower it again on a busy server.

If a DSN is set but `sentry-sdk` is not installed, Whombat logs a warning and
keeps running without Sentry.

### What is sent

- Unhandled errors with stack traces (code only, not variable values), and the
  Whombat version.
- Request routes, status codes, timings, and database query text with
  placeholders, such as `WHERE user.username = ?`.
- Log messages. Error logs (`logger.error` and `logger.exception`) are sent as
  events. INFO and WARNING logs are kept as breadcrumbs, the trail of what
  happened before an error. Debug logs are not sent. Output from local query
  logging is never sent.

Query parameter values, request bodies, cookies, request headers, URL query
string values and user details are not sent. Values that appear inside an error
message, such as a file path, are still included, so keep this in mind when
choosing between Sentry's hosted service and your own instance.

!!! warning "Keep user data out of log messages"

    Log messages are sent to Sentry exactly as written, and Sentry's data
    settings cannot filter them. When you add a `logger.info`, `logger.warning`
    or `logger.error` call, never include user data in the message or its
    arguments: usernames, email addresses, annotation content, file paths from
    a user's data, or query values. Log identifiers or counts instead.

## Local query logging

Whombat can log how it uses the database, so you can find the queries that run
most often and the ones that are slow. This is useful before deciding on
caching or query optimization.

Everything goes to the local Whombat logs.

### Turning it on

Set the `WHOMBAT_QUERY_MONITORING` environment variable before starting
Whombat:

```bash
WHOMBAT_QUERY_MONITORING=true whombat
```

You can also set `query_monitoring` to `true` in the Whombat settings file.

| Setting                             | Default | Meaning                                                        |
| ----------------------------------- | ------- | -------------------------------------------------------------- |
| `query_monitoring`                  | `false` | Turn monitoring on.                                            |
| `query_monitoring_slow_ms`          | `100`   | Queries slower than this many milliseconds log a warning.      |
| `query_monitoring_repeat_threshold` | `5`     | Log a warning when a request runs the same statement this often. |

Each setting also has a `WHOMBAT_` environment variable, for example
`WHOMBAT_QUERY_MONITORING_SLOW_MS=50`.

### What gets logged

For every request that touches the database, one line with the route, status,
number of queries, total query time, and how many queries were exact repeats of
an earlier query in the same request:

```
GET /api/v1/tags/ -> 200: 2 queries in 1.8 ms (0 exact repeats)
```

Two kinds of warnings follow when they apply:

- `Slow query (…ms): <SQL>` for queries over the slow threshold.
- `Query run N times in one request: <SQL>` for statements repeated at or above
  the threshold. A statement repeated with different values usually means a
  loop that issues one query per item. An exact repeat (same statement and
  same values) is a candidate for caching.

When Whombat shuts down, it logs the ten most used and ten slowest statements
seen since it started.

### Privacy

Only the SQL text with placeholders is logged, such as
`WHERE user.username = ?`. Parameter values are never logged or stored. They
are only hashed in memory to tell exact repeats apart from the same statement
run with different values.
