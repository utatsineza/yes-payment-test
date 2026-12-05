"""Manual check of the webhook. Start the API first (uvicorn app.main:app --reload),
then run:  python -m scripts.try_webhook
It sends a valid event, the same event again, and an event with a wrong signature."""
import json
import uuid

import httpx

from app.db import get_conn
from app.main import sign

BASE = "http://127.0.0.1:8000"

conn = get_conn()
row = conn.execute("SELECT id FROM payments WHERE status = 'pending' LIMIT 1").fetchone()
conn.close()
if row is None:
    raise SystemExit("No pending payment found. Run: python -m scripts.seed")

payment_id = row["id"]
event = {
    "event_id": "evt_" + uuid.uuid4().hex[:8],  # new id each run
    "payment_id": payment_id,
    "type": "payment.succeeded",
}
raw = json.dumps(event).encode()


def post(label: str, signature: str) -> None:
    r = httpx.post(f"{BASE}/webhooks/payment", content=raw,
                   headers={"X-Signature": signature})
    print(f"{label} -> {r.status_code} {r.json()}")


print("status before:", httpx.get(f"{BASE}/payments/{payment_id}").json()["status"])
post("1) valid signature ", sign(raw))
post("2) same event again", sign(raw))
post("3) wrong signature ", "not-a-real-signature")
print("status after: ", httpx.get(f"{BASE}/payments/{payment_id}").json()["status"])