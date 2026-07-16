# Config Schema

A funnel config is a YAML file. It describes database access, funnel steps,
period thresholds, and optional attribution rules. It must not contain literal
secrets.

## Top-level fields

```yaml
funnel_id: example_registration
funnel_name: Example Registration Funnel
version: 1

database: {}
periods: {}
steps: []
attribution: {}
```

| Field | Required | Description |
|---|---|---|
| `funnel_id` | Yes | Stable identifier used for state/report paths. |
| `funnel_name` | Yes | Human-readable report title. |
| `version` | No | Config version, defaults to `1`. |
| `database` | Yes | Database connection descriptor. |
| `periods` | No | Threshold and period settings. |
| `steps` | Yes | Ordered funnel steps, minimum 2. |
| `attribution` | No | Configurable attribution dimensions and checks. |

## Database

```yaml
database:
  db_type: postgresql
  host: db.example.internal
  port: 5432
  database: analytics
  username_env: FUNNEL_DB_USERNAME
  password_env: FUNNEL_DB_PASSWORD
  connect_timeout_seconds: 10
  readonly: true
```

`username_env` and `password_env` are environment variable names. They are
not the actual credential values.

Forbidden fields include `password`, `token`, `secret`, `connection_url`, and
`dsn` because they often contain plaintext secrets.

## Steps

Each step must return exactly one row with a numeric `value` column.

```yaml
steps:
  - step_id: 1
    step_name: Landing Page Visits
    sql: |
      SELECT COUNT(*) AS value
      FROM landing_events
      WHERE event_date BETWEEN :start_date AND :end_date
```

Rules:

- At least two steps are required.
- Step IDs must be unique and sorted ascending.
- SQL must be a single read-only `SELECT` or `WITH ... SELECT` statement.
- `:start_date` and `:end_date` are bound parameters supplied by the engine.
- Do not interpolate user text into SQL manually.

## Periods

```yaml
periods:
  timezone: UTC
  alert_threshold_pct: 10
  conversion_threshold_pp: 2
  uniformity_tolerance_pct: 5
```

## Attribution

```yaml
attribution:
  dimensions:
    - id: traffic
      name: Traffic
      checks:
        - id: top_volume_change
          type: threshold_pct
          metric: step_value_change_pct
          step_id: 1
          threshold_pct: 10
```

Supported check types:

- `threshold_pct`: absolute percentage change crosses a threshold.
- `threshold_pp`: conversion-rate percentage-point change crosses a threshold.
- `ratio_change`: ratio/share change crosses a threshold.

Initial supported metric names:

- `step_value_change_pct`
- `conversion_rate_change_pp`
