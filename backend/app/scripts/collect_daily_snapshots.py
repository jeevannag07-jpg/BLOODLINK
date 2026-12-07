"""Manual CLI runner for collecting daily BLOODLINK inventory snapshots.

Usage:
    python -m app.scripts.collect_daily_snapshots
"""

from app.database import SessionLocal
from app.services.snapshot_service import collect_daily_snapshots


def main() -> None:
    db = SessionLocal()
    try:
        summary = collect_daily_snapshots(db)
        print(
            "Daily snapshot collection complete: "
            f"created={summary['created']}, "
            f"updated={summary['updated']}, "
            f"expired_events_recorded={summary['expired_events_recorded']}, "
            f"demo_snapshots={summary['demo_snapshots']}, "
            f"operational_snapshots={summary['operational_snapshots']}"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
