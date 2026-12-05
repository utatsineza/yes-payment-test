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
    done_rng = random.Random(seed_value + 1)  # separate stream, so completion times do not change the other data
    conn = get_conn()
    # Recreate the tables so an older database file with a different layout cannot cause errors.
    conn.execute("DROP TABLE IF EXISTS webhook_events")
    conn.execute("DROP TABLE IF EXISTS payments")
    conn.commit()
    conn.close()
    init_db()
    conn = get_conn()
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
            # Completed payments finish a few minutes after creation; pending ones have no date yet.
            completed = None if status == "pending" else \
                (ts + timedelta(minutes=done_rng.randint(1, 30))).isoformat()
            conn.execute(
                "INSERT INTO payments "
                "(id, amount_minor, currency, method, status, created_at, completed_at) "
                "VALUES (?, ?, 'XOF', ?, ?, ?, ?)",
                (f"pay_{count + 1:04d}", rng.randint(5, 150) * 1000,
                 method, status, ts.isoformat(), completed),
            )
            count += 1
    conn.commit()
    conn.close()
    return count


if __name__ == "__main__":
    print(f"Seeded {seed()} mock payments.")
