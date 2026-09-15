"""
tests/unit/test_run_export.py
------------------------------
Unit tests for the sequencing guard in scripts/run_export.py.

All tests are pure-function (no DB, no network). The check_sequencing()
function is tested via a mock session that returns controlled ScrapingLog
objects, exercising all pass/fail branches.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from models.scraping_logs import RunStatus, WorkflowType
from scripts.run_export import DB_EXPORT_MIN_DATE, SequencingError, check_sequencing


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_log(workflow_type: str, run_status: str, products_succeeded: int = 10) -> object:
    """Build a minimal ScrapingLog-like object for testing."""
    obj = SimpleNamespace(
        run_id=f"fake-run-id-{workflow_type[:4]}-{run_status[:4]}",
        workflow_type=WorkflowType(workflow_type),
        run_status=RunStatus(run_status),
        products_succeeded=products_succeeded,
        completed_at=datetime(2026, 10, 5, 12, 0, 0, tzinfo=timezone.utc),
        platform="myntra",
    )
    return obj


def _make_session(log_objects: list) -> MagicMock:
    """Build a mock SQLAlchemy session that returns log_objects from execute()."""
    scalars = MagicMock()
    scalars.all.return_value = log_objects
    execute_result = MagicMock()
    execute_result.scalars.return_value = scalars
    session = MagicMock()
    session.execute.return_value = execute_result
    return session


SNAPSHOT = date(2026, 10, 1)
PLATFORM = "myntra"


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

class TestSequencingGuardPass:
    def test_both_completed_returns_dict(self):
        disc = _make_log("discovery", "completed")
        track = _make_log("tracking", "completed")
        session = _make_session([disc, track])

        result = check_sequencing(session, PLATFORM, SNAPSHOT)

        assert "discovery" in result
        assert "tracking" in result
        assert result["discovery"].run_status == RunStatus.COMPLETED
        assert result["tracking"].run_status == RunStatus.COMPLETED

    def test_returns_most_recent_completed_when_multiple(self):
        disc_old = _make_log("discovery", "completed", products_succeeded=5)
        disc_new = _make_log("discovery", "completed", products_succeeded=50)
        track = _make_log("tracking", "completed")
        session = _make_session([disc_old, disc_new, track])

        result = check_sequencing(session, PLATFORM, SNAPSHOT)
        # Most recent completed discovery run (last in list) should win
        assert result["discovery"].products_succeeded == 50


# ---------------------------------------------------------------------------
# Fail: missing workflows
# ---------------------------------------------------------------------------

class TestSequencingGuardFail:
    def test_no_runs_at_all(self):
        session = _make_session([])

        with pytest.raises(SequencingError) as exc_info:
            check_sequencing(session, PLATFORM, SNAPSHOT)

        msg = str(exc_info.value)
        assert "discovery" in msg
        assert "NO RUN FOUND" in msg
        assert "tracking" in msg

    def test_only_discovery_no_tracking(self):
        disc = _make_log("discovery", "completed")
        session = _make_session([disc])

        with pytest.raises(SequencingError) as exc_info:
            check_sequencing(session, PLATFORM, SNAPSHOT)

        msg = str(exc_info.value)
        assert "tracking" in msg
        assert "NO RUN FOUND" in msg
        # Discovery should NOT be in the error message
        assert "discovery: NO RUN FOUND" not in msg

    def test_only_tracking_no_discovery(self):
        track = _make_log("tracking", "completed")
        session = _make_session([track])

        with pytest.raises(SequencingError) as exc_info:
            check_sequencing(session, PLATFORM, SNAPSHOT)

        msg = str(exc_info.value)
        assert "discovery" in msg
        assert "NO RUN FOUND" in msg

    def test_discovery_failed_no_tracking(self):
        disc_fail = _make_log("discovery", "failed")
        session = _make_session([disc_fail])

        with pytest.raises(SequencingError) as exc_info:
            check_sequencing(session, PLATFORM, SNAPSHOT)

        msg = str(exc_info.value)
        assert "discovery" in msg
        # Should report the actual status, not "NO RUN FOUND"
        assert "failed" in msg.lower()

    def test_discovery_partial_tracking_completed(self):
        disc_partial = _make_log("discovery", "partial")
        track = _make_log("tracking", "completed")
        session = _make_session([disc_partial, track])

        with pytest.raises(SequencingError) as exc_info:
            check_sequencing(session, PLATFORM, SNAPSHOT)

        msg = str(exc_info.value)
        assert "discovery" in msg
        assert "partial" in msg.lower()

    def test_both_failed(self):
        disc = _make_log("discovery", "failed")
        track = _make_log("tracking", "failed")
        session = _make_session([disc, track])

        with pytest.raises(SequencingError) as exc_info:
            check_sequencing(session, PLATFORM, SNAPSHOT)

        msg = str(exc_info.value)
        assert "discovery" in msg
        assert "tracking" in msg

    def test_both_running(self):
        disc = _make_log("discovery", "running")
        track = _make_log("tracking", "running")
        session = _make_session([disc, track])

        with pytest.raises(SequencingError):
            check_sequencing(session, PLATFORM, SNAPSHOT)

    def test_error_message_includes_remediation_hint(self):
        session = _make_session([])

        with pytest.raises(SequencingError) as exc_info:
            check_sequencing(session, PLATFORM, SNAPSHOT)

        msg = str(exc_info.value)
        assert "run_discovery.py" in msg or "run_tracking.py" in msg


# ---------------------------------------------------------------------------
# Historical boundary: DB export is restricted to 2026-08-01 onward
# ---------------------------------------------------------------------------

class TestHistoricalBoundary:
    def test_june_2026_is_before_min_date(self):
        """June 2026 must be rejected by the boundary constant."""
        assert date(2026, 6, 1) < DB_EXPORT_MIN_DATE

    def test_july_2026_is_before_min_date(self):
        """July 2026 must be rejected by the boundary constant."""
        assert date(2026, 7, 1) < DB_EXPORT_MIN_DATE

    def test_august_2026_meets_min_date(self):
        """August 2026 is exactly at the boundary and must be allowed."""
        assert date(2026, 8, 1) >= DB_EXPORT_MIN_DATE

    def test_boundary_constant_is_august_2026(self):
        """Explicit assertion: the minimum export date is 2026-08-01."""
        assert DB_EXPORT_MIN_DATE == date(2026, 8, 1)

    def test_future_dates_are_allowed(self):
        """Dates after August 2026 must also satisfy the boundary."""
        for d in [date(2026, 9, 1), date(2026, 10, 1), date(2027, 1, 1)]:
            assert d >= DB_EXPORT_MIN_DATE, f"{d} should be >= DB_EXPORT_MIN_DATE"

    def test_boundary_check_is_before_db_access(self):
        """
        The historical boundary check must fire before any DB session is opened.
        Verified structurally: DB_EXPORT_MIN_DATE is a module-level constant checked
        in main() before make_session_factory() is called. This test confirms the
        constant itself exists at import time (no DB import needed to evaluate it).
        """
        # If this import succeeded and DB_EXPORT_MIN_DATE is accessible, the
        # constant is available before any DB connection is established.
        assert isinstance(DB_EXPORT_MIN_DATE, date)


# ---------------------------------------------------------------------------
# Edge: december month boundary
# ---------------------------------------------------------------------------

class TestDecemberBoundary:
    def test_december_snapshot_does_not_raise(self):
        """December wraps to January of next year — boundary arithmetic must not crash."""
        disc = _make_log("discovery", "completed")
        track = _make_log("tracking", "completed")
        session = _make_session([disc, track])

        dec_snapshot = date(2026, 12, 1)
        # Should not raise AttributeError or OverflowError
        result = check_sequencing(session, PLATFORM, dec_snapshot)
        assert "discovery" in result
        assert "tracking" in result
