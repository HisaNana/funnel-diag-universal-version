---
name: funnel-diag
description: Configurable traffic-funnel monitoring and diagnosis. Use when asked to analyze a conversion funnel, diagnose a drop in a multi-step conversion process, or produce daily/weekly/monthly/quarterly funnel reports from a SQL data source.
---

# funnel-diag

A platform-agnostic skill for monitoring and diagnosing multi-step traffic
conversion funnels (registration flows, checkout flows, lead funnels, content
distribution funnels, etc.) backed by a read-only MySQL or PostgreSQL data
source.

This skill does **not**:

- Send messages to any chat platform, group, or channel. It only produces a
  Markdown report string/artifact. Delivering that artifact anywhere is the
  caller's responsibility.
- Manage cron/scheduling. An external scheduler invokes this skill's CLI once
  per period and is responsible for triggering it on a cadence.
- Store credentials. Database usernames/passwords are resolved from
  environment variables at runtime and are never written to config files,
  logs, or reports.

## When to use this skill

- The user has (or wants to define) a multi-step conversion funnel backed by
  a SQL database and wants recurring or on-demand analysis of it.
- The user wants to know whether a metric drop is caused by a top-of-funnel
  traffic change or a specific step's efficiency problem.
- The user wants a daily/weekly/monthly/quarterly report with increasing
  analytical depth (see "Report tiers" below).

## Required inputs

1. **A funnel config file** (YAML). See `configs/example-funnel.yaml` and
   `skill/references/config-schema.md` for the full schema. At minimum it
   defines: `funnel_id`, `funnel_name`, a `database` connection descriptor
   (host/port/database/db_type + *environment variable names* for
   credentials, never literal secrets), and 2+ `steps`, each with a
   parameterized read-only SQL template using `:start_date`/`:end_date`.
2. **Runtime environment variables** matching the `username_env`/
   `password_env` names declared in the config. These must be injected by
   whatever is invoking this skill (a chat bot runtime, a personal script, an
   external scheduler) - never hardcoded.
3. **A period type**: `daily`, `weekly`, `monthly`, or `quarterly`.
4. **A state directory** (optional, defaults to `.state`) where snapshot
   history, generated reports, and (optionally) the funnel config itself are
   persisted between runs. See "Persistence" below - this directory is not
   guaranteed to survive across invocations in every hosting environment.

## How to run it

```bash
# Validate a config before first use
python -m funnel_diag validate-config --config-file configs/example-funnel.yaml

# Produce one report for a given period
python -m funnel_diag run \
  --config-file configs/example-funnel.yaml \
  --period weekly \
  --state-dir .state
```

The `run` command prints the rendered Markdown report to stdout and also
saves it under `<state-dir>/reports/<funnel_id>/<period>/`. The caller (bot,
scheduler, human) decides what to do with that Markdown - post it to a chat,
save it to a knowledge base, email it, etc.

## Report tiers

| Tier | Comparison | Content |
|---|---|---|
| Daily | DoD | Step value table + alert flag only. No attribution. |
| Weekly | WoW | + conversion-rate change table, simple traffic-vs-step-efficiency diagnosis. |
| Monthly | MoM/YoY | + full attribution dimension breakdown, quantified contribution estimate, recommendations. |
| Quarterly | QoQ/YoY | + structural-vs-one-off judgment, root-cause chain, prioritized (P0/P1) recommendations. |

All section text is generated from the funnel's configured step names and
attribution dimension names - nothing is hardcoded to a specific business
domain.

## Persistence

If the working directory is not guaranteed to survive between invocations
(common for sandboxed or ephemeral bot runtimes), do **not** rely solely on
the default local-file storage backend (`LocalJsonStorage`). Instead:

- Have the caller pass the previous run's exported state back in as an
  argument/context each invocation, and re-import it before calling `run`
  (see `funnel-diag export-state`).
- Or point `--state-dir` at a durably-mounted path if one is available in
  your environment.
- Or implement the `StorageBackend` protocol (`src/funnel_diag/storage.py`)
  against a real durable store and pass it into the pipeline instead of
  `LocalJsonStorage` - the analysis/report code does not change.

## Safety notes

- Only `SELECT`/`WITH ... SELECT` statements are accepted; write/DDL
  keywords are rejected before any query runs (`src/funnel_diag/safety.py`).
- Use a genuinely read-only database account in addition to this
  application-layer check - the check is a guardrail, not a sandbox.
- Never print resolved credential values; only report which environment
  variable name is missing if credentials cannot be resolved.
- One step's query failure does not fail the whole report; it is marked
  missing and the rest of the analysis proceeds (per PRD reliability
  requirements).

## Reference docs

- `skill/references/config-schema.md` - full config schema and field
  semantics.
- `skill/references/scheduler-integration.md` - how an external scheduler
  should invoke this skill per period type.
- `skill/references/security.md` - credential handling and SQL safety
  details.
