import hashlib
import hmac
import json
import os
import sqlite3
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request

from .db import get_conn, init_db

app = FastAPI(title="YES Sandbox Payment Status API (mock data only)")
init_db()

# In real use the secret comes from the environment / a secrets manager, never from code.
# The fallback exists only so the sandbox runs locally.
def webhook_secret() -> bytes:
    return os.environ.get("WEBHOOK_SECRET", "local-sandbox-secret").encode()


EVENT_TO_STATUS = {
    "payment.succeeded": "succeeded",
    "payment.failed": "failed",
    "payment.refunded": "refunded",
}
# Only these status changes are legal. Anything else (for example failed -> succeeded)
# is treated as out-of-order or suspicious and is not applied.
ALLOWED_TRANSITIONS = {
    ("pending", "succeeded"),
    ("pending", "failed"),
    ("succeeded", "refunded"),
}


def sign(raw_body: bytes) -> str:
    """HMAC-SHA256 signature of the raw request body (hex)."""
    return hmac.new(webhook_secret(), raw_body, hashlib.sha256).hexdigest()


@app.get("/payments/{payment_id}")
def get_payment_status(payment_id: str):
    conn = get_conn()
    row = conn.execute(
        "SELECT id, status, amount_minor, currency, method, created_at, completed_at "
        "FROM payments WHERE id = ?",  # parameterised query: no SQL injection
        (payment_id,),
    ).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return dict(row)


@app.post("/webhooks/payment")
async def payment_webhook(request: Request):
    raw = await request.body()

    # 1) Authenticate the sender BEFORE trusting anything in the payload.
    #    compare_digest avoids timing attacks.
    signature = request.headers.get("X-Signature", "")
    if not hmac.compare_digest(signature, sign(raw)):
        raise HTTPException(status_code=401, detail="Invalid signature")

    # 2) Validate the payload.
    try:
        event = json.loads(raw)
        event_id = str(event["event_id"])
        payment_id = str(event["payment_id"])
        new_status = EVENT_TO_STATUS[event["type"]]
    except (ValueError, KeyError, TypeError):
        raise HTTPException(status_code=400, detail="Malformed event")

    conn = get_conn()
    try:
        payment = conn.execute(
            "SELECT status FROM payments WHERE id = ?", (payment_id,)
        ).fetchone()
        if payment is None:
            raise HTTPException(status_code=404, detail="Unknown payment")

        # 3) Duplicate handling: try to record the event. If this event_id was
        #    already processed, the PRIMARY KEY rejects it and we do nothing else.
        #    Returning 200 tells the provider "received", so it stops retrying.
        try:
            conn.execute(
                "INSERT INTO webhook_events (event_id, payment_id, event_type, received_at) "
                "VALUES (?, ?, ?, ?)",
                (event_id, payment_id, event["type"],
                 datetime.now(timezone.utc).isoformat()),
            )
        except sqlite3.IntegrityError:
            return {"result": "duplicate_ignored"}

        # 4) Apply the status change only if the transition is legal.
        if (payment["status"], new_status) not in ALLOWED_TRANSITIONS:
            conn.commit()  # keep the event record so a replay is still ignored
            return {"result": "ignored_invalid_transition"}

        conn.execute(
            "UPDATE payments SET status = ?, completed_at = ? WHERE id = ?",
            (new_status, datetime.now(timezone.utc).isoformat(), payment_id),
        )
        conn.commit()  # event record and status change are saved together
        return {"result": "applied", "status": new_status}
    finally:
        conn.close()
