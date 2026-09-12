"""
tests/unit/test_logging_framework.py
Tests for logging_framework and storage/request_cache.
No network, no DB, no live platform access required.
"""

import json
import tempfile
import time
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest


# ===========================================================================
# RequestCache
# ===========================================================================

class TestRequestCache:

    @pytest.fixture
    def cache(self, tmp_path):
        from storage.request_cache import RequestCache
        return RequestCache(db_path=tmp_path / "test.db")

    def test_not_fetched_initially(self, cache):
        assert not cache.already_fetched("myntra", "abc123", "2026-06")

    def test_mark_and_check(self, cache):
        cache.mark_fetched("myntra", "abc123", "2026-06")
        assert cache.already_fetched("myntra", "abc123", "2026-06")

    def test_different_month_not_seen(self, cache):
        cache.mark_fetched("myntra", "abc123", "2026-06")
        assert not cache.already_fetched("myntra", "abc123", "2026-05")

    def test_different_platform_not_seen(self, cache):
        cache.mark_fetched("myntra", "abc123", "2026-06")
        assert not cache.already_fetched("flipkart", "abc123", "2026-06")

    def test_mark_is_idempotent(self, cache):
        cache.mark_fetched("myntra", "abc123", "2026-06")
        cache.mark_fetched("myntra", "abc123", "2026-06")  # no exception
        assert cache.count("myntra", "2026-06") == 1

    def test_filter_unseen_returns_already_fetched_ids(self, cache):
        cache.mark_fetched("myntra", "id1", "2026-06")
        cache.mark_fetched("myntra", "id2", "2026-06")
        seen = cache.filter_unseen("myntra", ["id1", "id2", "id3"], "2026-06")
        assert seen == {"id1", "id2"}

    def test_filter_unseen_empty_input(self, cache):
        assert cache.filter_unseen("myntra", [], "2026-06") == set()

    def test_count(self, cache):
        for i in range(5):
            cache.mark_fetched("myntra", f"id{i}", "2026-06")
        assert cache.count("myntra", "2026-06") == 5
        assert cache.count("flipkart", "2026-06") == 0

    def test_purge_old_months(self, cache):
        cache.mark_fetched("myntra", "id1", "2026-05")
        cache.mark_fetched("myntra", "id2", "2026-06")
        deleted = cache.purge_old_months("2026-06")
        assert deleted == 1
        assert not cache.already_fetched("myntra", "id1", "2026-05")
        assert cache.already_fetched("myntra", "id2", "2026-06")

    def test_context_manager(self, tmp_path):
        from storage.request_cache import RequestCache
        with RequestCache(db_path=tmp_path / "ctx.db") as cache:
            cache.mark_fetched("myntra", "x", "2026-06")
            assert cache.already_fetched("myntra", "x", "2026-06")


# ===========================================================================
# AuditLogger
# ===========================================================================

class TestAuditLogger:

    @pytest.fixture
    def audit(self, tmp_path):
        from logging_framework.audit_logger import AuditLogger
        return AuditLogger(base_dir=tmp_path)

    def test_log_creates_file(self, audit, tmp_path):
        audit.log("test_event", foo="bar")
        audit.close()
        log_files = list((tmp_path / "audit").glob("*.jsonl"))
        assert len(log_files) == 1

    def test_log_is_valid_json(self, audit, tmp_path):
        audit.log("test_event", foo="bar", count=42)
        audit.close()
        log_file = next((tmp_path / "audit").glob("*.jsonl"))
        record = json.loads(log_file.read_text())
        assert record["event"] == "test_event"
        assert record["foo"] == "bar"
        assert record["count"] == 42
        assert "ts" in record

    def test_multiple_logs_appended(self, audit, tmp_path):
        audit.log("event_a")
        audit.log("event_b")
        audit.close()
        log_file = next((tmp_path / "audit").glob("*.jsonl"))
        lines = log_file.read_text().strip().splitlines()
        assert len(lines) == 2
        events = [json.loads(l)["event"] for l in lines]
        assert events == ["event_a", "event_b"]

    def test_context_manager(self, tmp_path):
        from logging_framework.audit_logger import AuditLogger
        with AuditLogger(base_dir=tmp_path) as a:
            a.log("ctx_event")
        log_file = next((tmp_path / "audit").glob("*.jsonl"))
        record = json.loads(log_file.read_text())
        assert record["event"] == "ctx_event"

    def test_convenience_methods(self, audit, tmp_path):
        audit.run_started("r1", "myntra", "discovery")
        audit.product_fetched("myntra", "pid1", "https://example.com", 200)
        audit.snapshot_upserted("myntra", "pid1", "2026-06")
        audit.product_delisted("myntra", "pid2", "2026-05")
        audit.robots_checked("myntra", "allowed")
        audit.fetch_error("myntra", "https://example.com", "timeout", attempt=2)
        audit.run_finished("r1", "myntra", "completed", products_fetched=10)
        audit.close()

        log_file = next((tmp_path / "audit").glob("*.jsonl"))
        lines = log_file.read_text().strip().splitlines()
        assert len(lines) == 7
        events = [json.loads(l)["event"] for l in lines]
        assert events == [
            "run_started", "product_fetched", "snapshot_upserted",
            "product_delisted", "robots_checked", "fetch_error", "run_finished",
        ]


# ===========================================================================
# RunLogger
# ===========================================================================

class TestRunLogger:

    @pytest.fixture
    def logger_pair(self, tmp_path):
        from logging_framework.audit_logger import AuditLogger
        from logging_framework.run_logger import RunLogger
        audit = AuditLogger(base_dir=tmp_path)
        run = RunLogger("run-001", "myntra", "discovery", audit=audit, base_dir=tmp_path)
        return run, audit, tmp_path

    def test_start_and_finish(self, logger_pair):
        run, audit, tmp_path = logger_pair
        run.start()
        run.inc("products_fetched", 10)
        run.inc("errors", 1)
        run.finish("completed")
        audit.close()

        runs_file = tmp_path / "runs.jsonl"
        assert runs_file.exists()
        record = json.loads(runs_file.read_text())
        assert record["run_id"] == "run-001"
        assert record["platform"] == "myntra"
        assert record["status"] == "completed"
        assert record["products_fetched"] == 10
        assert record["errors"] == 1

    def test_inc_accumulates(self, logger_pair):
        run, audit, tmp_path = logger_pair
        run.start()
        run.inc("products_fetched")
        run.inc("products_fetched")
        run.inc("products_fetched", 5)
        run.finish("completed")
        audit.close()

        record = json.loads((tmp_path / "runs.jsonl").read_text())
        assert record["products_fetched"] == 7

    def test_set_counter(self, logger_pair):
        run, audit, tmp_path = logger_pair
        run.start()
        run.set("panel_size", 360)
        run.finish("completed")
        audit.close()

        record = json.loads((tmp_path / "runs.jsonl").read_text())
        assert record["panel_size"] == 360

    def test_duration_recorded(self, logger_pair):
        run, audit, tmp_path = logger_pair
        run.start()
        time.sleep(0.05)
        run.finish("completed")
        audit.close()

        record = json.loads((tmp_path / "runs.jsonl").read_text())
        assert record["duration_seconds"] >= 0.04

    def test_db_bridge_called(self, tmp_path):
        from logging_framework.audit_logger import AuditLogger
        from logging_framework.run_logger import RunLogger

        mock_session = MagicMock()
        mock_log_row = MagicMock()
        mock_create = MagicMock(return_value=mock_log_row)
        mock_finalize = MagicMock()

        audit = AuditLogger(base_dir=tmp_path)
        run = RunLogger("r2", "myntra", "tracking", audit=audit, base_dir=tmp_path)
        run.attach_db(mock_session, create_fn=mock_create, finalize_fn=mock_finalize)

        run.start()
        run.inc("products_fetched", 5)
        run.finish("completed")
        audit.close()

        mock_create.assert_called_once()
        mock_finalize.assert_called_once()
        # Verify session.commit() called after create and after finalize
        assert mock_session.commit.call_count >= 2

    def test_summary_has_expected_keys(self, logger_pair):
        run, audit, tmp_path = logger_pair
        run.start()
        s = run.summary()
        audit.close()

        for key in ("run_id", "platform", "workflow", "status", "duration_seconds",
                    "products_fetched", "errors", "snapshots_upserted"):
            assert key in s, f"Missing key: {key}"


# ===========================================================================
# AlertHandler
# ===========================================================================

class TestAlertHandler:

    @pytest.fixture
    def handler(self, tmp_path):
        from logging_framework.alert_handler import AlertHandler
        return AlertHandler(base_dir=tmp_path, print_to_stdout=False)

    def _read_alerts(self, tmp_path) -> list[dict]:
        alerts_file = tmp_path / "alerts.jsonl"
        if not alerts_file.exists():
            return []
        return [json.loads(l) for l in alerts_file.read_text().strip().splitlines()]

    def test_no_alert_below_warning_threshold(self, handler, tmp_path):
        result = handler.check_error_rate(errors=1, total=20, platform="myntra", run_id="r1")
        assert result is None
        assert self._read_alerts(tmp_path) == []

    def test_warning_at_threshold(self, handler, tmp_path):
        # 2/20 = 10% = exactly warning threshold
        result = handler.check_error_rate(errors=2, total=20, platform="myntra", run_id="r1")
        assert result == "WARNING"
        alerts = self._read_alerts(tmp_path)
        assert len(alerts) == 1
        assert alerts[0]["level"] == "WARNING"
        assert alerts[0]["code"] == "ELEVATED_ERROR_RATE"

    def test_critical_above_critical_threshold(self, handler, tmp_path):
        # 6/20 = 30% > 25%
        result = handler.check_error_rate(errors=6, total=20, platform="myntra", run_id="r1")
        assert result == "CRITICAL"
        alerts = self._read_alerts(tmp_path)
        assert alerts[0]["level"] == "CRITICAL"

    def test_zero_total_no_alert(self, handler, tmp_path):
        result = handler.check_error_rate(errors=0, total=0, platform="myntra", run_id="r1")
        assert result is None

    def test_empty_run_critical(self, handler, tmp_path):
        result = handler.check_empty_run(0, "myntra", "r1")
        assert result == "CRITICAL"
        alerts = self._read_alerts(tmp_path)
        assert alerts[0]["code"] == "EMPTY_RUN"

    def test_nonempty_run_no_alert(self, handler, tmp_path):
        result = handler.check_empty_run(50, "myntra", "r1")
        assert result is None

    def test_robots_blocked_critical(self, handler, tmp_path):
        result = handler.check_robots_blocked(1, "myntra", "r1", ["/tshirts"])
        assert result == "CRITICAL"
        alerts = self._read_alerts(tmp_path)
        assert alerts[0]["code"] == "ROBOTS_BLOCKED"
        assert alerts[0]["blocked_paths"] == ["/tshirts"]

    def test_no_robots_block_no_alert(self, handler, tmp_path):
        result = handler.check_robots_blocked(0, "myntra", "r1")
        assert result is None

    def test_panel_shrinkage_warning(self, handler, tmp_path):
        result = handler.check_panel_shrinkage(
            current_size=300, expected_size=360,
            platform="myntra", run_id="r1",
        )
        assert result == "WARNING"
        alerts = self._read_alerts(tmp_path)
        assert alerts[0]["code"] == "PANEL_SHRINKAGE"

    def test_no_panel_shrinkage_alert_within_threshold(self, handler, tmp_path):
        result = handler.check_panel_shrinkage(
            current_size=350, expected_size=360,
            platform="myntra", run_id="r1",
        )
        assert result is None

    def test_alert_includes_ts_field(self, handler, tmp_path):
        handler.check_empty_run(0, "myntra", "r1")
        alerts = self._read_alerts(tmp_path)
        assert "ts" in alerts[0]

    def test_audit_logger_receives_alert(self, tmp_path):
        from logging_framework.audit_logger import AuditLogger
        from logging_framework.alert_handler import AlertHandler

        with AuditLogger(base_dir=tmp_path) as audit:
            h = AlertHandler(audit=audit, base_dir=tmp_path, print_to_stdout=False)
            h.check_empty_run(0, "myntra", "r1")

        audit_file = next((tmp_path / "audit").glob("*.jsonl"))
        records = [json.loads(l) for l in audit_file.read_text().strip().splitlines()]
        alert_records = [r for r in records if r.get("event") == "alert"]
        assert len(alert_records) == 1
        assert alert_records[0]["code"] == "EMPTY_RUN"


# ===========================================================================
# configure_logging (smoke test only — no assertion on output format)
# ===========================================================================

class TestConfigureLogging:

    def test_human_mode_does_not_raise(self):
        from logging_framework.setup import configure_logging
        configure_logging(level="WARNING", human=True)

    def test_json_mode_does_not_raise(self):
        from logging_framework.setup import configure_logging
        configure_logging(level="WARNING", human=False)
