import json
import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("YES_DB", "test-bootstrap.db")

from app.db import get_conn, init_db  # noqa: E402
from app.main import app, sign  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("YES_DB", str(tmp_path / "test.db"))
    init_db()
    conn = get_conn()
    conn.execute(
        "INSERT INTO payments (id, amount_minor, currency, method, status, created_at) "
        "VALUES ('pay_1', 10000, 'XOF', 'card', 'pending', '2026-11-01T10:00:00+00:00')"
    )
    conn.commit()
    conn.close()


def send(event: dict, signature: str | None = None):
    raw = json.dumps(event).encode()
    headers = {"X-Signature": signature if signature is not None else sign(raw)}
    return client.post("/webhooks/payment", content=raw, headers=headers)


def status_of(payment_id="pay_1"):
    return client.get(f"/payments/{payment_id}").json()["status"]


def test_status_lookup():
    r = client.get("/payments/pay_1")
    assert r.status_code == 200
    assert r.json()["status"] == "pending"


def test_status_lookup_unknown_payment():
    assert client.get("/payments/nope").status_code == 404


def test_valid_webhook_updates_status():
    r = send({"event_id": "evt_1", "payment_id": "pay_1", "type": "payment.succeeded"})
    assert r.status_code == 200
    assert r.json()["result"] == "applied"
    assert status_of() == "succeeded"


def test_completion_time_is_set_when_status_changes():
    assert client.get("/payments/pay_1").json()["completed_at"] is None
    send({"event_id": "evt_c", "payment_id": "pay_1", "type": "payment.succeeded"})
    assert client.get("/payments/pay_1").json()["completed_at"] is not None


def test_bad_signature_is_rejected_and_changes_nothing():
    r = send({"event_id": "evt_2", "payment_id": "pay_1", "type": "payment.succeeded"},
             signature="not-a-valid-signature")
    assert r.status_code == 401
    assert status_of() == "pending"


def test_duplicate_event_is_ignored():
    event = {"event_id": "evt_3", "payment_id": "pay_1", "type": "payment.succeeded"}
    assert send(event).json()["result"] == "applied"
    second = send(event)
    assert second.status_code == 200
    assert second.json()["result"] == "duplicate_ignored"
    assert status_of() == "succeeded"


def test_invalid_transition_is_ignored():
    send({"event_id": "evt_4", "payment_id": "pay_1", "type": "payment.failed"})
    r = send({"event_id": "evt_5", "payment_id": "pay_1", "type": "payment.succeeded"})
    assert r.json()["result"] == "ignored_invalid_transition"
    assert status_of() == "failed"


def test_malformed_payload_is_rejected():
    raw = b'{"hello": "world"}'
    r = client.post("/webhooks/payment", content=raw, headers={"X-Signature": sign(raw)})
    assert r.status_code == 400


def test_success_rate_query_excludes_pending():
    conn = get_conn()
    conn.execute("DELETE FROM payments")
    rows = [("a", "succeeded"), ("b", "succeeded"), ("c", "failed"), ("d", "pending")]
    for pid, st in rows:
        conn.execute(
            "INSERT INTO payments (id, amount_minor, currency, method, status, created_at) "
            "VALUES (?, 1000, 'XOF', 'card', ?, '2026-11-02T09:00:00+00:00')",
            (pid, st),
        )
    conn.commit()
    sql = open("sql/success_rate_by_day.sql").read()
    result = conn.execute(sql).fetchall()
    conn.close()
    assert len(result) == 1
    assert result[0]["success_rate_pct"] == 66.7  # 2 successes out of 3 completed
