"""Initialize database tables and seed default data."""

import datetime
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from database.db import init_db, get_session
from database.models import DailySnapshot

INITIAL_CAPITAL = 500000.00


def seed_default_snapshot():
    with get_session() as s:
        existing = s.query(DailySnapshot).count()
        if existing == 0:
            snap = DailySnapshot(
                date=datetime.date.today(),
                total_capital=INITIAL_CAPITAL,
                deployed_capital=0.00,
                realized_pnl=0.00,
                unrealized_pnl=0.00,
                market_regime="NEUTRAL",
            )
            s.add(snap)
            s.commit()
            print("Seeded default daily snapshot with Rs 5,00,000 capital.")
        else:
            print(f"Daily snapshots already present ({existing}); skipping seed.")


def main():
    init_db()
    seed_default_snapshot()
    print("Database setup complete.")


if __name__ == "__main__":
    main()
