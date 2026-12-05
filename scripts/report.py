"""Run the SQL reports against the sandbox database and print the results."""
import pathlib
import sys

from app.db import get_conn

SQL_DIR = pathlib.Path(__file__).resolve().parent.parent / "sql"


def run(name: str) -> None:
    query = (SQL_DIR / name).read_text()
    conn = get_conn()
    rows = conn.execute(query).fetchall()
    conn.close()
    print(f"\n== {name} ==")
    if not rows:
        print("(no rows)")
        return
    cols = rows[0].keys()
    print(" | ".join(cols))
    for r in rows:
        print(" | ".join(str(r[c]) for c in cols))


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "success_rate_by_day.sql")
