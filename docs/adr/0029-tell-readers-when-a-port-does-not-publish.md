# ADR-0029: Tell the readers of a port when it does not publish

**Status:** Accepted (built, proof P1 step 2). **Relates to**
[ADR-0003](0003-data-mesh-domains.md) and [ADR-0008](0008-monorepo-module-boundaries.md) (domain
isolation),
[ADR-0015](0015-scaling-the-transform-layer.md) (per-model write-audit-publish),
[ADR-0016](0016-event-driven-ingestion.md) (alerts to the owning domain).

## Context
When a port's build fails, or its audit quarantines it, the port keeps its last good version. The
domains that read it don't fail. They keep building on that version (proof P1). That is the
behaviour we want, because one domain's bad night shouldn't stop the others.

The cost is that a reader runs on older data without knowing it. Alerts went only to the owning
domain (ADR-0016), and only for landing problems. A reader found out when someone noticed the
numbers hadn't moved. Feedback on proof P1 put it plainly: the use cases that depend on a port
should be told, not left to find out by themselves.

## Decision
When a port that another domain reads does not publish, every domain that reads it gets one alert,
on its own route.

1. **Who reads a port comes from the data products.** A domain reads `<domain>.<port>` when one of
   its data product definitions lists it under `inputs:` (`products.readers_of`). Nothing new is
   declared, and a reader that doesn't list its input isn't told, which is one more reason to list
   it.
2. **The reader's own route.** The alert goes to the `alerts:` entry of the reading domain's
   registry file, the same route its landing alerts use. Kind `port.not_published`. The subject
   names the port and the reader's data products that keep building on the last good version.
3. **In the transform DAG, per port.** Each port another domain reads gets a `tell_readers_<port>`
   task after the port's last task (its publish, or its model's test), with trigger rule
   `one_failed`. It runs when the port's build, tests or audit failed, or when something it is
   built from failed. It is skipped when the port publishes.
4. **Once per run.** The dedup key is port, reader and run. A later run that fails again alerts
   again, so the reader knows the port is still on its last good version.
5. **The owner isn't alerted here.** Its failed run already shows in its own DAG.

## Consequences
- A reader learns that a port it depends on is stale when it happens, with the port and its own
  affected products named.
- The alert says the port didn't publish. It doesn't say how old the reader's data now is. Adding
  the last good version's time is a next step.
- The CLI path (`publish.py`, `wap.publish_domain`) logs a quarantine but doesn't alert readers.
  Airflow is the scheduled path, and the CLI is for local runs and backfills.
