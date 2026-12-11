
import argparse
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

REQUIRED_FILES = (
    "raw_positions.parquet",
    "computed_positions.parquet",
    "prices.json",
    "metadata.json",
)

RETENTION_DAYS = 365


def snapshot_date(folder: Path):
    """Return completion timestamp for a complete snapshot, else None."""
    try:
        if not all((folder / name).is_file() for name in REQUIRED_FILES):
            return None

        metadata = json.loads((folder / "metadata.json").read_text())
        completed = datetime.fromisoformat(
            metadata["completed_utc"].replace("Z", "+00:00")
        )

        if completed.tzinfo is None:
            return None

        return completed.astimezone(timezone.utc)

    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def apply_retention(data_dir: Path, now=None, retention_days=RETENTION_DAYS):
    """Prune expired valid snapshots, preserving the latest valid one."""
    data_dir = Path(data_dir)
    root = data_dir / "snapshots"

    if not root.is_dir():
        raise RuntimeError("Snapshots directory not found")

    if retention_days <= 0:
        raise ValueError("retention_days must be positive")

    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    cutoff = now.astimezone(timezone.utc) - timedelta(
        days=retention_days
    )

    valid = []

    for folder in root.iterdir():
        if not folder.is_dir() or folder.name.startswith("."):
            continue

        date = snapshot_date(folder)
        if date is not None:
            valid.append((date, folder))

    if not valid:
        raise RuntimeError("No valid snapshots available")

    latest_date, latest = max(valid, key=lambda item: (item[0], item[1].name))

    removed = []

    for date, folder in valid:
        if date < cutoff and folder != latest:
            shutil.rmtree(folder)
            removed.append(folder.name)

    (data_dir / "latest.json").write_text(
        json.dumps({"snapshot": latest.name}, indent=2) + "\n"
    )

    print(f"Latest valid snapshot: {latest.name}")
    print(f"Retention: {retention_days} days")
    print(f"Expired snapshots removed: {len(removed)}")

    return latest.name, removed


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args()

    apply_retention(args.data_dir)
