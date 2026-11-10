"""Readers of a port that did not publish are told on their own route (ADR-0029)."""

from contextlib import nullcontext
from pathlib import Path

from dgp_platform_orchestration import reader_alerts

REPO = Path(__file__).resolve().parents[4]


def test_readers_come_from_data_product_inputs():
    assert reader_alerts.readers("customer_experience", "reviews") == {
        "sales": ["sales.sales_performance"]
    }


def test_only_ports_another_domain_reads():
    assert reader_alerts.ports_with_readers("customer_experience") == ["reviews"]
    assert reader_alerts.ports_with_readers("sales") == []


def test_tell_alerts_each_reading_domain_once_per_run(monkeypatch):
    sent = []

    def send(conn, repo_root, **alert):
        sent.append(alert)
        return True

    monkeypatch.setenv("PLATFORM_LOADER_PASSWORD", "x")
    monkeypatch.setattr(reader_alerts.db, "connect", lambda settings: nullcontext(None))
    monkeypatch.setattr(reader_alerts.ledger, "ensure_schema", lambda conn: None)
    monkeypatch.setattr(reader_alerts.alerts, "send", send)

    told = reader_alerts.tell(REPO, "customer_experience", "reviews", "run-1", "its build failed")

    assert told == ["sales"]
    (alert,) = sent
    assert alert["domain"] == "sales"
    assert alert["kind"] == "port.not_published"
    assert alert["dedup_key"] == "port.not_published:customer_experience.reviews:sales:run-1"
    assert "sales.sales_performance keeps building on its last good version" in alert["subject"]
