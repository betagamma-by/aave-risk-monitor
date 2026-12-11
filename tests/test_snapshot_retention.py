
import json
from datetime import datetime, timedelta, timezone

import pytest

from snapshot_retention import apply_retention


NOW = datetime(2026, 12, 7, tzinfo=timezone.utc)


def make_snapshot(root, name, age_days, complete=True):
    folder = root / "snapshots" / name
    folder.mkdir(parents=True)

    completed = NOW - timedelta(days=age_days)

    (folder / "metadata.json").write_text(
        json.dumps({"completed_utc": completed.isoformat()})
    )

    if complete:
        for filename in (
            "raw_positions.parquet",
            "computed_positions.parquet",
            "prices.json",
        ):
            (folder / filename).touch()

    return folder


def test_recent_snapshots_retained(tmp_path):
    folder = make_snapshot(tmp_path, "recent", 30)

    latest, removed = apply_retention(tmp_path, now=NOW)

    assert folder.exists()
    assert latest == "recent"
    assert removed == []


def test_expired_snapshots_deleted(tmp_path):
    old = make_snapshot(tmp_path, "old", 400)
    recent = make_snapshot(tmp_path, "recent", 2)

    latest, removed = apply_retention(tmp_path, now=NOW)

    assert not old.exists()
    assert recent.exists()
    assert latest == "recent"
    assert removed == ["old"]


def test_latest_snapshot_always_preserved(tmp_path):
    only = make_snapshot(tmp_path, "only", 400)

    latest, removed = apply_retention(tmp_path, now=NOW)

    assert only.exists()
    assert latest == "only"
    assert removed == []


def test_incomplete_snapshot_not_selected(tmp_path):
    make_snapshot(tmp_path, "valid", 3)
    make_snapshot(tmp_path, "incomplete", 1, complete=False)

    latest, _ = apply_retention(tmp_path, now=NOW)

    assert latest == "valid"
    assert json.loads(
        (tmp_path / "latest.json").read_text()
    )["snapshot"] == "valid"


def test_no_valid_snapshots_fails(tmp_path):
    make_snapshot(tmp_path, "incomplete", 1, complete=False)

    with pytest.raises(RuntimeError, match="No valid snapshots"):
        apply_retention(tmp_path, now=NOW)


def test_exact_retention_boundary(tmp_path):
    boundary = make_snapshot(tmp_path, "boundary", 365)
    latest = make_snapshot(tmp_path, "latest", 1)

    apply_retention(tmp_path, now=NOW)

    assert boundary.exists()
    assert latest.exists()


def test_naive_timestamp_not_selected(tmp_path):
    make_snapshot(tmp_path, "valid", 3)
    bad = make_snapshot(tmp_path, "naive", 1)

    (bad / "metadata.json").write_text(
        json.dumps({"completed_utc": "2026-12-06T00:00:00"})
    )

    latest, _ = apply_retention(tmp_path, now=NOW)
    assert latest == "valid"
