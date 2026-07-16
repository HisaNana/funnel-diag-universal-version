# Scheduler Integration

This skill does not run its own scheduler and does not send messages. An
external scheduler should invoke the CLI at the desired cadence, inject
runtime credentials through environment variables, capture stdout, and deliver
or store the generated Markdown however it chooses.

## Example cadence

```bash
# Daily report
python -m funnel_diag run --config-file configs/example-funnel.yaml --period daily --state-dir .state

# Weekly report
python -m funnel_diag run --config-file configs/example-funnel.yaml --period weekly --state-dir .state

# Monthly report
python -m funnel_diag run --config-file configs/example-funnel.yaml --period monthly --state-dir .state

# Quarterly report
python -m funnel_diag run --config-file configs/example-funnel.yaml --period quarterly --state-dir .state
```

## Ephemeral runtime guidance

If the working directory may be wiped between runs, the scheduler must treat
this skill as a stateless worker:

1. Restore the latest config and snapshot history into the runtime before
   invoking `run`, or point `--state-dir` at a durable mount.
2. Inject credential environment variables for this invocation only.
3. Capture the Markdown report from stdout and deliver it externally.
4. Export and persist new state outside the runtime after the command exits.

The default local state backend is useful for local development and durable
mounts, but it is not a durable storage guarantee by itself.
