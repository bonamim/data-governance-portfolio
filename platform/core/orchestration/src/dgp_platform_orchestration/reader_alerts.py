"""Tell the domains that read a port when it did not publish (ADR-0029).

When a port's build fails or its audit quarantines it, the port keeps its last good version and
the domains that read it keep building on that (proof P1). That is the intended behaviour, but
the readers would otherwise have to notice the older data by themselves. So each domain whose
data products list the port under ``inputs:`` gets one alert on its own route (the ``alerts:``
entry of ``governance/domains/<domain>.yaml``, the same route as its landing alerts).

Who reads a port comes from the data product definitions (``products.readers_of``). Nothing new
is declared. The owning domain is not alerted here: its own failed run already shows in Airflow.

An alert is deduplicated per run: a run that fails again later alerts again, so readers know the
port is still on its last good version.
"""

from __future__ import annotations

import logging
import os
from collections import defaultdict
from pathlib import Path

from dgp_governance import products
from dgp_platform_ingestion import alerts, db, ledger
from dgp_platform_ingestion.settings import PostgresSettings

log = logging.getLogger("dgp.reader_alerts")

KIND = "port.not_published"


def readers(domain: str, port: str) -> dict[str, list[str]]:
    """Reading domain -> its data products that list ``<domain>.<port>`` as an input. The owning
    domain itself is left out."""
    out: dict[str, list[str]] = defaultdict(list)
    for product in products.readers_of(domain, port):
        reader = product.split(".")[0]
        if reader != domain:
            out[reader].append(product)
    return dict(out)


def ports_with_readers(domain: str) -> list[str]:
    """The domain's output ports that at least one other domain reads."""
    return sorted(p for p in products.output_ports(domain) if readers(domain, p))


def tell(repo_root: Path, domain: str, port: str, run_id: str, reason: str) -> list[str]:
    """Alert every domain that reads ``<domain>.<port>`` that it did not publish in ``run_id``.
    Returns the domains alerted (one already alerted for this run is not alerted again)."""
    told = []
    loader = PostgresSettings.analytics("platform_loader", os.environ["PLATFORM_LOADER_PASSWORD"])
    with db.connect(loader) as conn:
        ledger.ensure_schema(conn)
        for reader, reading in sorted(readers(domain, port).items()):
            verb = "keeps" if len(reading) == 1 else "keep"
            sent = alerts.send(
                conn,
                repo_root,
                domain=reader,
                kind=KIND,
                subject=f"{domain}.{port} did not publish ({reason}). "
                f"{', '.join(reading)} {verb} building on its last good version.",
                dedup_key=f"{KIND}:{domain}.{port}:{reader}:{run_id}",
                detail={
                    "port": f"{domain}.{port}",
                    "run_id": run_id,
                    "reason": reason,
                    "reading": reading,
                },
            )
            if sent:
                told.append(reader)
    log.info("%s.%s did not publish: told %s", domain, port, ", ".join(told) or "nobody new")
    return told
