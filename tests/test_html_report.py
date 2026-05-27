"""
Unit tests for HTML report generator.
"""

import pytest
from pathlib import Path

from src.reporter.html_report import HtmlReportGenerator
from src.engine.executor import ExecutionSummary, ExecutionResult, ExecutionStatus


class TestHtmlReportGenerator:
    """Tests for HtmlReportGenerator."""

    def setup_method(self):
        """Set up test fixtures."""
        # Use project templates directory
        template_dir = str(Path(__file__).parent.parent / "templates")
        self.generator = HtmlReportGenerator(template_dir=template_dir)

    def test_generate_with_all_pass(self):
        """Test HTML generation when all tests pass."""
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
            total=5, passed=5, failed=0, errors=0,
            total_duration_ms=250.0, results=results
        )

        html = self.generator.generate(summary)

        # Check that HTML contains key elements
        assert "CDSS 规则引擎测试报告" in html
        assert "总用例数" in html
        assert "通过" in html
        # With all pass, should show congratulations message
        assert "所有测试用例均已通过" in html

    def test_generate_with_failures(self):
        """Test HTML generation with failing tests."""
        results = [
            ExecutionResult(
                case_id="fail-1",
                case_title="Failing test",
                status=ExecutionStatus.FAIL,
                expected_output={"warning_level": "ok"},
                actual_output={"warning_level": "warning"},
                duration_ms=50.0,
            ),
        ]

        summary = ExecutionSummary(
            total=1, passed=0, failed=1, errors=0,
            total_duration_ms=50.0, results=results
        )

        html = self.generator.generate(summary)

        assert "失败" in html
        assert "fail-1" in html
        assert "缺陷清单" in html

    def test_generate_with_errors(self):
        """Test HTML generation with errors."""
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
            total=1, passed=0, failed=0, errors=1,
            total_duration_ms=50.0, results=results
        )

        html = self.generator.generate(summary)

        assert "错误" in html
        assert "Connection timeout" in html

    def test_write_report_to_file(self, tmp_path):
        """Test writing HTML report to a file."""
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

        output_file = tmp_path / "report.html"
        self.generator.generate_and_write(summary, str(output_file))

        assert output_file.exists()
        content = output_file.read_text(encoding='utf-8')
        assert "CDSS 规则引擎测试报告" in content

    def test_html_contains_pie_chart(self):
        """Test that HTML contains pie chart element."""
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

        html = self.generator.generate(summary)

        assert 'id="pieChart"' in html
        assert "通过率" in html

    def test_html_contains_search_functionality(self):
        """Test that HTML contains search bar."""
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

        html = self.generator.generate(summary)

        assert 'id="searchInput"' in html
        assert 'onkeyup="filterTable()"' in html

    def test_generate_empty_summary(self):
        """Test HTML generation with empty summary."""
        summary = ExecutionSummary(
            total=0, passed=0, failed=0, errors=0,
            total_duration_ms=0.0, results=[]
        )

        html = self.generator.generate(summary)

        assert "总用例数" in html
        assert "0" in html
        # Should show all pass message even with 0 tests
        assert "所有测试用例均已通过" in html


if __name__ == "__main__":
    pytest.main([__file__, "-v"])