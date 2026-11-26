"""The data product standard: a purpose starts with a verb, inputs are real output ports."""

from pathlib import Path

import check_data_products as cdp
import pytest
import yaml
from dgp_governance import products

PORTS = {"sales.orders", "customer.customers"}
DOMAINS = {"sales", "customer", "marketplace"}


def _product(root: Path, **fields) -> products.DataProduct:
    folder = root / "domains" / "sales" / "data_products"
    folder.mkdir(parents=True, exist_ok=True)
    definition = {
        "name": "sales_performance",
        "type": "consumer-aligned",
        "purpose": "Report order and revenue performance by customer location.",
        "owner": {"team": "sales"},
        "consumers": [{"team": "marketplace", "use_case": "Prioritise seller recruitment."}],
        "inputs": ["sales.orders", "customer.customers"],
        **fields,
    }
    path = folder / "sales_performance.yaml"
    path.write_text(yaml.safe_dump(definition), encoding="utf-8")
    return products.DataProduct.load(path)


def _violations(product: products.DataProduct) -> list[str]:
    return cdp.product_violations(product, DOMAINS, PORTS)


def test_a_valid_definition_passes(tmp_repo: Path) -> None:
    assert _violations(_product(tmp_repo)) == []


@pytest.mark.parametrize(
    "purpose", ["A table of sales by state", "Sales numbers by state", "The orders, published."]
)
def test_a_purpose_must_start_with_a_verb(tmp_repo: Path, purpose: str) -> None:
    (problem,) = _violations(_product(tmp_repo, purpose=purpose))
    assert "must start with a verb" in problem


def test_a_short_purpose_is_still_refused(tmp_repo: Path) -> None:
    (problem,) = _violations(_product(tmp_repo, purpose="Sales numbers"))
    assert "one-sentence verb + object" in problem


@pytest.mark.parametrize("ref", ["sales_raw.orders", "sales_bronze.brz_orders", "sales.returns"])
def test_an_input_must_be_an_output_port_that_exists(tmp_repo: Path, ref: str) -> None:
    (problem,) = _violations(_product(tmp_repo, inputs=["sales.orders", ref]))
    assert f"input '{ref}' is not an output port" in problem


def test_an_input_that_is_not_domain_dot_product_is_refused(tmp_repo: Path) -> None:
    (problem,) = _violations(_product(tmp_repo, inputs=["orders"]))
    assert "must be a <domain>.<product> output port" in problem


def test_the_real_definitions_pass() -> None:
    ports = cdp.published_ports()
    assert {"sales.orders", "customer.customers", "customer_experience.reviews"} <= ports
    domains = {p.owner for p in products.data_products()} | DOMAINS
    for product in products.data_products():
        assert cdp.product_violations(product, domains, ports) == [], product.path
