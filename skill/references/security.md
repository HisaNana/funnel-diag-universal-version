# Security Notes

## Credential handling

- Config files contain environment variable names such as
  `FUNNEL_DB_USERNAME` and `FUNNEL_DB_PASSWORD`, never literal credentials.
- `credentials.py` resolves those variables at runtime and keeps values in
  memory only.
- Missing-credential errors name only the missing environment variable, not
  any secret value.
- Generated reports and persisted snapshots do not include credentials.

## SQL safety

The SQL safety layer is conservative. It rejects:

- Non-`SELECT` statements.
- Multi-statement SQL.
- Common write/control keywords such as `INSERT`, `UPDATE`, `DELETE`, `DROP`,
  `ALTER`, `CREATE`, `TRUNCATE`, `GRANT`, and `REVOKE`.
- Unknown named placeholders.

The database account should still be read-only at the database permission
level. Application checks are guardrails, not a replacement for least
privilege.

## Data retention

The default local state backend persists configs, snapshots, and generated
reports under `.state/`. If that directory is on an ephemeral filesystem, the
caller must export state and persist it elsewhere between runs.
