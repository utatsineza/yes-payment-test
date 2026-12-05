"""Generate FICTITIOUS sample payments. No real data is used anywhere.

The data is synthetic and deterministic (fixed random seed). I deliberately made
mobile-money payments fail more often on one day, so the report has something to find.
"""
import random
from datetime import datetime, timedelta, timezone

from app.db import get_conn, init_db

SPIKE_DAY_OFFSET = 9  # day index with a mobile-money failure spike


def seed(n_days: int = 14, per_day: int = 25, seed_value: int = 42) -> int:
    rng = random.Random(seed_value)
    init_db()
    conn = get_conn()
    conn.execute("DELETE FROM webhook_events")
    conn.execute("DELETE FROM payments")
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    count = 0
    for d in range(n_days):
        for i in range(per_day):
            method = rng.choice(["mobile_money", "card"])
            fail_prob = 0.06 if method == "card" else 0.08
            if d == SPIKE_DAY_OFFSET and method == "mobile_money":
                fail_prob = 0.45
            roll = rng.random()
            status = "failed" if roll < fail_prob else "succeeded"
            if d == n_days - 1 and rng.random() < 0.2:
                status = "pending"  # most recent payments may still be pending
            if status == "succeeded" and rng.random() < 0.03:
                status = "refunded"
            ts = start + timedelta(days=d, minutes=rng.randint(0, 1439))
            conn.execute(
                "INSERT INTO payments (id, amount_cents, currency, method, status, created_at) "
                "VALUES (?, ?, 'XOF', ?, ?, ?)",
                (f"pay_{count + 1:04d}", rng.randint(5, 150) * 1000,
                 method, status, ts.isoformat()),
            )
            count += 1
    conn.commit()
    conn.close()
    return count


if __name__ == "__main__":
    print(f"Seeded {seed()} mock payments.")
