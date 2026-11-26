#!/usr/bin/env python3
"""Data product definitions meet the standard (governance/standards/data-product.md).

A valid product has a purpose that starts with a verb, a type and an owner, a named consumer with a
use case, output ports backed by valid ODCS contracts, inputs that name output ports that exist,
and, for an aggregate, at least three consuming teams.
"""

from __future__ import annotations

import re
import sys

from _checks import lint_contract, report
from dgp_governance import checks, products, registry
from dgp_governance.repo import relative, root

TYPES = {"source-aligned", "aggregate", "consumer-aligned"}
INPUT = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")  # <domain>.<product>

# A purpose says what the product does, so it opens with a verb ("Publish ...", "Report ..."). A
# verb can't be recognised reliably without a language model, so the accepted ones are listed: a
# product that needs another adds it here, in a reviewed pull request.
PURPOSE_VERBS = frozenset(
    {
        "aggregate",
        "attach",
        "count",
        "describe",
        "detect",
        "expose",
        "forecast",
        "identify",
        "link",
        "list",
        "map",
        "measure",
        "monitor",
        "provide",
        "publish",
        "rank",
        "record",
        "report",
        "score",
        "serve",
        "summarise",
        "summarize",
        "track",
    }
)


def _purpose_violation(purpose: object) -> str | None:
    """Why a purpose isn't a one-sentence verb + object, or None if it is."""
    if not isinstance(purpose, str) or len(purpose.split()) < 3:
        return "'purpose' must be a one-sentence verb + object"
    verb = purpose.split()[0].strip(",.:").lower()
    if verb not in PURPOSE_VERBS:
        return (
            f"'purpose' must start with a verb (got {purpose.split()[0]!r}). Accepted: "
            f"{', '.join(sorted(PURPOSE_VERBS))}. A new one goes in PURPOSE_VERBS"
        )
    return None


def _field_violations(
    product: products.DataProduct, domains: set[str], ports: set[str]
) -> list[str]:
    """Purpose, type, owner, consumers and inputs: what the definition itself must say."""
    defn, where = product.definition, relative(product.path)
    errs: list[str] = []
    if problem := _purpose_violation(defn.get("purpose", "")):
        errs.append(f"{where}: {problem}")
    kind = defn.get("type")
    if kind not in TYPES:
        errs.append(f"{where}: 'type' must be one of {sorted(TYPES)} (got {kind!r})")
    if product.owner not in domains:
        errs.append(f"{where}: 'owner.team' must be a known domain (got {product.owner!r})")
    with_use_case = [c for c in defn.get("consumers") or [] if (c or {}).get("use_case")]
    if not with_use_case:
        errs.append(f"{where}: needs a consumer with a use_case (no use case, no product)")
    if kind == "aggregate" and len(with_use_case) < 3:
        errs.append(f"{where}: aggregate needs >= 3 consuming teams (has {len(with_use_case)})")
    for ref in product.inputs:
        if not INPUT.match(ref):
            errs.append(f"{where}: input '{ref}' must be a <domain>.<product> output port")
        elif ref not in ports:
            errs.append(
                f"{where}: input '{ref}' is not an output port (never raw or internal layers). "
                f"Ports: {', '.join(sorted(ports))}"
            )
    return errs


def _port_violations(product: products.DataProduct) -> list[str]:
    """Every declared output port names a contract that exists and is valid ODCS."""
    where = relative(product.path)
    errs: list[str] = []
    for port in product.definition.get("output_ports") or []:
        contract = (port or {}).get("contract")
        if not contract:
            errs.append(f"{where}: an output_port is missing 'contract'")
        elif not (root() / contract).exists():
            errs.append(f"{where}: output_port contract not found: {contract}")
        else:
            valid, detail = lint_contract(root() / contract)
            if not valid:
                errs.append(f"{contract}: invalid ODCS contract\n      {detail}")
    return errs


def published_ports() -> set[str]:
    """Every output port in the repository, as ``<domain>.<port>``."""
    return {f"{port.domain}.{port.name}" for port in products.output_ports().values()}


def product_violations(
    product: products.DataProduct, domains: set[str], ports: set[str]
) -> list[str]:
    """What one data product definition gets wrong, given the known domains and output ports."""
    return _field_violations(product, domains, ports) + _port_violations(product)


def main() -> int:
    domains = set(registry.domain_names())
    all_products = products.data_products()
    ports = published_ports()
    return report(
        [v for p in all_products for v in product_violations(p, domains, ports)],
        name="Data products",
        failed="Data product governance violations",
        ok=f"{checks.plural(len(all_products), 'product')}, all valid",
        see="governance/standards/data-product.md",
    )


if __name__ == "__main__":
    sys.exit(main())
