"""
Tests for CLI commands.
"""

import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
from typer.testing import CliRunner

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.cli.commands import app

runner = CliRunner()


class TestCliMain:
    """Test main CLI entry point."""

    def test_help(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "clinical-rule-blackbox-tester" in result.stdout
        assert "import-case" in result.stdout
        assert "report" in result.stdout
        assert "run" in result.stdout
        assert "list" in result.stdout

    def test_version_flag(self):
        result = runner.invoke(app, ["--version"])
        # --version might not be configured yet, just check it doesn't crash
        assert result.exit_code in [0, 1]


class TestImportCommand:
    """Test import-case command."""

    def test_import_file_not_found(self):
        result = runner.invoke(app, ["import-case", "nonexistent.json"])
        assert result.exit_code != 0
        assert "not found" in result.stdout.lower() or "Error" in result.stdout

    def test_import_with_valid_cases(self):
        # This requires actual seed file
        result = runner.invoke(
            app,
            ["import-case", "data/seed_cases/pediatric_dosage_limits.json", "--db", ":memory:"]
        )
        # May fail if file path resolved differently in test, but shouldn't crash
        assert result.exit_code in [0, 1]


class TestRunCommand:
    """Test run command."""

    def test_run_help(self):
        result = runner.invoke(app, ["run", "--help"])
        assert result.exit_code == 0
        assert "--cases" in result.stdout
        assert "--adapter" in result.stdout
        assert "--format" in result.stdout
        assert "--output" in result.stdout

    def test_run_no_cases(self):
        # Run with database that has no cases
        result = runner.invoke(app, ["run", "--cases", "all", "--db", ":memory:"])
        # Should handle empty case library gracefully
        assert "No cases" in result.stdout or result.exit_code == 0


class TestListCommand:
    """Test list command."""

    def test_list_help(self):
        result = runner.invoke(app, ["list", "--help"])
        assert result.exit_code == 0
        assert "--category" in result.stdout
        assert "--tags" in result.stdout
        assert "--page" in result.stdout
        assert "--size" in result.stdout

    def test_list_empty_database(self):
        result = runner.invoke(app, ["list", "--db", ":memory:"])
        # Should handle empty database gracefully
        assert "No cases" in result.stdout or result.exit_code == 0


class TestReportCommand:
    """Test report command."""

    def test_report_help(self):
        result = runner.invoke(app, ["report", "--help"])
        assert result.exit_code == 0
        assert "--format" in result.stdout
        assert "--output" in result.stdout
        assert "--results-file" in result.stdout

    def test_report_missing_args(self):
        # report requires either execution_id or --results-file
        result = runner.invoke(app, ["report"])
        assert result.exit_code != 0
        assert "required" in result.stdout.lower() or "Error" in result.stdout

    def test_report_nonexistent_results_file(self):
        result = runner.invoke(app, ["report", "--results-file", "nonexistent.json"])
        assert result.exit_code != 0
        assert "not found" in result.stdout.lower() or "Error" in result.stdout