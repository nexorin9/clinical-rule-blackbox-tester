"""
Unit tests for JSON report generator.
"""

import json
import pytest
from datetime import datetime

from src.reporter.json_report import (
    JsonReportGenerator,
    DefectReport,
    DefectEntry,
    ReportSummary,
)
from src.engine.executor import ExecutionSummary, ExecutionResult, ExecutionStatus


class TestJsonReportGenerator:
    """Tests for JsonReportGenerator."""

    def setup_method(self):
        """Set up test fixtures."""
        self.generator = JsonReportGenerator()

    def test_generate_with_all_pass(self):
        """Test report generation when all tests pass."""
        results = [
            ExecutionResult(
                case_id=f"test-{i}",
                case_title=f"Test {i}",
                status=ExecutionStatus.PASS,
                expected_output={"warning_level": "ok"},
                actual_output={"warning_level": "ok"},
                duration_ms=50.0,
            )
            for i in range(5)
        ]

        summary = ExecutionSummary(
            total=5,
            passed=5,
            failed=0,
            errors=0,
            total_duration_ms=250.0,
            results=results,
        )

        report = self.generator.generate(summary)

        assert report["summary"]["total"] == 5
        assert report["summary"]["passed"] == 5
        assert report["summary"]["failed"] == 0
        assert report["summary"]["errors"] == 0
        assert report["summary"]["pass_rate"] == 1.0
        assert len(report["defects"]) == 0

    def test_generate_with_failures(self):
        """Test report generation with failing tests."""
        results = [
            ExecutionResult(
                case_id="pass-1",
                case_title="Passing test",
                status=ExecutionStatus.PASS,
                expected_output={"warning_level": "ok"},
                actual_output={"warning_level": "ok"},
                duration_ms=50.0,
            ),
            ExecutionResult(
                case_id="fail-1",
                case_title="Failing test",
                status=ExecutionStatus.FAIL,
                expected_output={"warning_level": "ok"},
                actual_output={"warning_level": "warning", "message": "Exceeded"},
                duration_ms=50.0,
            ),
        ]

        summary = ExecutionSummary(
            total=2,
            passed=1,
            failed=1,
            errors=0,
            total_duration_ms=100.0,
            results=results,
        )

        report = self.generator.generate(summary)

        assert report["summary"]["total"] == 2
        assert report["summary"]["passed"] == 1
        assert report["summary"]["failed"] == 1
        assert len(report["defects"]) == 1
        assert report["defects"][0]["case_id"] == "fail-1"

    def test_generate_with_errors(self):
        """Test report generation with errors."""
        results = [
            ExecutionResult(
                case_id="error-1",
                case_title="Error test",
                status=ExecutionStatus.ERROR,
                expected_output={"warning_level": "ok"},
                actual_output=None,
                duration_ms=50.0,
                error_message="Connection timeout",
            ),
        ]

        summary = ExecutionSummary(
            total=1,
            passed=0,
            failed=0,
            errors=1,
            total_duration_ms=50.0,
            results=results,
        )

        report = self.generator.generate(summary)

        assert len(report["defects"]) == 1
        assert report["defects"][0]["case_id"] == "error-1"
        assert report["defects"][0]["error_message"] == "Connection timeout"

    def test_write_report_to_file(self, tmp_path):
        """Test writing report to a file."""
        results = [
            ExecutionResult(
                case_id="test-1",
                case_title="Test 1",
                status=ExecutionStatus.PASS,
                duration_ms=50.0,
            )
        ]

        summary = ExecutionSummary(
            total=1, passed=1, failed=0, errors=0,
            total_duration_ms=50.0, results=results
        )

        report = self.generator.generate(summary)
        output_file = tmp_path / "report.json"

        self.generator.write_report(report, str(output_file))

        assert output_file.exists()
        with open(output_file, 'r') as f:
            loaded = json.load(f)
        assert loaded["summary"]["total"] == 1

    def test_report_structure(self):
        """Test that report has required structure."""
        results = [
            ExecutionResult(
                case_id="test-1",
                case_title="Test 1",
                status=ExecutionStatus.PASS,
                duration_ms=50.0,
            )
        ]

        summary = ExecutionSummary(
            total=1, passed=1, failed=0, errors=0,
            total_duration_ms=50.0, results=results
        )

        report = self.generator.generate(summary)

        # Check top-level structure
        assert "summary" in report
        assert "defects" in report
        assert "timestamp" in report
        assert "report_version" in report

        # Check summary structure
        summary_keys = {"total", "passed", "failed", "errors", "pass_rate", "total_duration_ms", "execution_timestamp"}
        assert set(report["summary"].keys()) == summary_keys

    def test_empty_execution_summary(self):
        """Test generation with empty execution summary."""
        summary = ExecutionSummary(
            total=0, passed=0, failed=0, errors=0,
            total_duration_ms=0.0, results=[]
        )

        report = self.generator.generate(summary)

        assert report["summary"]["total"] == 0
        assert report["summary"]["pass_rate"] == 0.0
        assert len(report["defects"]) == 0

    def test_generate_without_inputs(self):
        """Test generation without including input data."""
        results = [
            ExecutionResult(
                case_id="test-1",
                case_title="Test 1",
                status=ExecutionStatus.FAIL,
                expected_output={"warning_level": "ok"},
                actual_output={"warning_level": "warning"},
                duration_ms=50.0,
            )
        ]

        summary = ExecutionSummary(
            total=1, passed=0, failed=1, errors=0,
            total_duration_ms=50.0, results=results
        )

        report = self.generator.generate(summary, include_inputs=False)

        assert len(report["defects"]) == 1
        # input_data should be empty dict when include_inputs=False
        assert report["defects"][0]["input_data"] == {}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])