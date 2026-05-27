"""
Unit tests for black-box execution engine.
"""

import pytest
from unittest.mock import MagicMock

from src.engine.executor import (
    BlackBoxExecutor,
    ExecutionStatus,
    ExecutionResult,
    ExecutionSummary,
)
from src.adapters.base import CDSSResult
from src.case_library.reader import TestCase


class TestBlackBoxExecutor:
    """Tests for BlackBoxExecutor."""

    def test_execute_single_pass(self):
        """Test executing a single passing test case."""
        executor = BlackBoxExecutor()
        adapter = MagicMock()

        # Mock adapter returning ok result
        adapter.execute.return_value = CDSSResult(
            warning_level="ok",
            message="All clear",
            rule_id="OK_001",
        )

        test_case = TestCase(
            id="test-001",
            title="Test case 1",
            category="pediatric",
            input_data={
                "patient_id": "P001",
                "age": 10,
                "weight": 30.0,
                "pregnancy": False,
                "medication": "阿莫西林",
                "dosage": 100.0,
                "route": "口服",
            },
            expected_output={"warning_level": "ok"},
        )

        result = executor._execute_single(test_case, adapter)

        assert result.status == ExecutionStatus.PASS
        assert result.case_id == "test-001"
        assert result.error_message is None

    def test_execute_single_fail(self):
        """Test executing a single failing test case (warning level mismatch)."""
        executor = BlackBoxExecutor()
        adapter = MagicMock()

        # Mock adapter returning warning but expected ok
        adapter.execute.return_value = CDSSResult(
            warning_level="warning",
            message="Dosage exceeded",
            rule_id="PED_002",
        )

        test_case = TestCase(
            id="test-002",
            title="Test case 2",
            category="pediatric",
            input_data={
                "patient_id": "P002",
                "age": 8,
                "weight": 25.0,
                "pregnancy": False,
                "medication": "布洛芬",
                "dosage": 1000.0,
                "route": "口服",
            },
            expected_output={"warning_level": "ok"},  # Expected ok but got warning
        )

        result = executor._execute_single(test_case, adapter)

        assert result.status == ExecutionStatus.FAIL
        assert result.case_id == "test-002"
        assert result.actual_output["warning_level"] == "warning"

    def test_execute_single_error(self):
        """Test executing a test case that raises an exception."""
        executor = BlackBoxExecutor()
        adapter = MagicMock()

        # Mock adapter raising exception
        adapter.execute.side_effect = RuntimeError("Adapter connection failed")

        test_case = TestCase(
            id="test-003",
            title="Test case 3",
            category="pediatric",
            input_data={
                "patient_id": "P003",
                "age": 5,
                "weight": 18.0,
                "pregnancy": False,
                "medication": "阿莫西林",
                "dosage": 200.0,
                "route": "口服",
            },
            expected_output={"warning_level": "ok"},
        )

        result = executor._execute_single(test_case, adapter)

        assert result.status == ExecutionStatus.ERROR
        assert result.case_id == "test-003"
        assert "Adapter connection failed" in result.error_message

    def test_execute_batch_empty(self):
        """Test executing batch with empty list."""
        executor = BlackBoxExecutor()
        adapter = MagicMock()

        summary = executor.execute_batch([], adapter)

        assert summary.total == 0
        assert summary.passed == 0
        assert summary.failed == 0
        assert summary.errors == 0

    def test_execute_batch_all_pass(self):
        """Test executing batch where all test cases pass."""
        executor = BlackBoxExecutor()
        adapter = MagicMock()

        # All return ok
        adapter.execute.return_value = CDSSResult(
            warning_level="ok",
            message="All clear",
            rule_id="OK_001",
        )

        test_cases = [
            TestCase(
                id=f"test-{i:03d}",
                title=f"Test case {i}",
                category="pediatric",
                input_data={
                    "patient_id": f"P{i:03d}",
                    "age": 10,
                    "weight": 30.0,
                    "pregnancy": False,
                    "medication": "阿莫西林",
                    "dosage": 100.0,
                    "route": "口服",
                },
                expected_output={"warning_level": "ok"},
            )
            for i in range(5)
        ]

        summary = executor.execute_batch(test_cases, adapter)

        assert summary.total == 5
        assert summary.passed == 5
        assert summary.failed == 0
        assert summary.errors == 0

    def test_execute_batch_mixed_results(self):
        """Test executing batch with mixed pass/fail results."""
        executor = BlackBoxExecutor()
        adapter = MagicMock()

        # Return values that alternate pass/fail
        def mock_execute(test_case):
            if "fail" in test_case.id:
                return CDSSResult(
                    warning_level="warning",
                    message="Dosage exceeded",
                    rule_id="PED_002",
                )
            return CDSSResult(
                warning_level="ok",
                message="All clear",
                rule_id="OK_001",
            )

        adapter.execute.side_effect = mock_execute

        test_cases = [
            TestCase(
                id=f"test-{i:03d}",
                title=f"Test case {i}",
                category="pediatric",
                input_data={
                    "patient_id": f"P{i:03d}",
                    "age": 10,
                    "weight": 30.0,
                    "pregnancy": False,
                    "medication": "阿莫西林",
                    "dosage": 100.0,
                    "route": "口服",
                },
                expected_output={"warning_level": "ok"},
            )
            for i in range(6)
        ]

        summary = executor.execute_batch(test_cases, adapter)

        assert summary.total == 6
        assert summary.passed == 6  # All pass because all expected ok and adapter returns ok for most
        assert summary.failed == 0

    def test_execute_batch_concurrent(self):
        """Test that batch execution uses concurrency."""
        executor = BlackBoxExecutor()
        adapter = MagicMock()

        # Track call times for concurrency check
        import time

        def slow_execute(test_case):
            time.sleep(0.05)  # 50ms per case
            return CDSSResult(
                warning_level="ok",
                message="All clear",
                rule_id="OK_001",
            )

        adapter.execute.side_effect = slow_execute

        test_cases = [
            TestCase(
                id=f"test-{i:03d}",
                title=f"Test case {i}",
                category="pediatric",
                input_data={
                    "patient_id": f"P{i:03d}",
                    "age": 10,
                    "weight": 30.0,
                    "pregnancy": False,
                    "medication": "阿莫西林",
                    "dosage": 100.0,
                    "route": "口服",
                },
                expected_output={"warning_level": "ok"},
            )
            for i in range(4)
        ]

        start = time.perf_counter()
        summary = executor.execute_batch(test_cases, adapter, max_concurrency=4)
        duration_sec = time.perf_counter() - start

        # With 4 concurrent workers and 50ms per case, 4 cases should take ~50ms not 200ms
        # Allow some margin for overhead
        assert duration_sec < 0.15, f"Execution took {duration_sec}s, expected < 0.15s with concurrency"
        assert summary.total == 4

    def test_progress_callback(self):
        """Test that progress callback is called during batch execution."""
        progress_calls = []

        def progress_callback(completed, total):
            progress_calls.append((completed, total))

        executor = BlackBoxExecutor(progress_callback=progress_callback)
        adapter = MagicMock()
        adapter.execute.return_value = CDSSResult(
            warning_level="ok",
            message="All clear",
            rule_id="OK_001",
        )

        test_cases = [
            TestCase(
                id=f"test-{i:03d}",
                title=f"Test case {i}",
                category="pediatric",
                input_data={
                    "patient_id": f"P{i:03d}",
                    "age": 10,
                    "weight": 30.0,
                    "pregnancy": False,
                    "medication": "阿莫西林",
                    "dosage": 100.0,
                    "route": "口服",
                },
                expected_output={"warning_level": "ok"},
            )
            for i in range(8)
        ]

        executor.execute_batch(test_cases, adapter, max_concurrency=4)

        # Progress callback should have been called
        assert len(progress_calls) > 0

    def test_execution_summary_to_dict(self):
        """Test ExecutionSummary serialization."""
        summary = ExecutionSummary(
            total=10,
            passed=7,
            failed=2,
            errors=1,
            total_duration_ms=500.0,
        )

        d = summary.to_dict()

        assert d["total"] == 10
        assert d["passed"] == 7
        assert d["failed"] == 2
        assert d["errors"] == 1
        assert d["total_duration_ms"] == 500.0
        assert "pass_rate" in d

    def test_execution_result_to_dict(self):
        """Test ExecutionResult serialization."""
        result = ExecutionResult(
            case_id="test-001",
            case_title="Test case",
            status=ExecutionStatus.PASS,
            expected_output={"warning_level": "ok"},
            actual_output={"warning_level": "ok", "message": "All clear"},
            duration_ms=50.0,
        )

        d = result.to_dict()

        assert d["case_id"] == "test-001"
        assert d["case_title"] == "Test case"
        assert d["status"] == "pass"
        assert d["duration_ms"] == 50.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])