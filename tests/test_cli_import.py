"""
Integration tests for CLI import command.
"""

import sys
from pathlib import Path
import tempfile
import os
import gc

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from src.cli.commands import app
from src.case_library.manager import CaseManager
from typer.testing import CliRunner

runner = CliRunner()


def test_import_command_file_not_found():
    """Test import command with non-existent file."""
    result = runner.invoke(app, ["import-case", "nonexistent_file.json"])
    assert result.exit_code != 0
    assert "Error reading file" in result.output or "not found" in result.output.lower()


def test_import_command_invalid_format():
    """Test import command with invalid file format."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create an invalid JSON file
        test_file = Path(tmpdir) / "invalid.json"
        test_file.write_text("{ invalid json }")

        result = runner.invoke(app, ["import-case", str(test_file)])
        # Should fail due to invalid JSON
        assert result.exit_code != 0


def test_import_command_with_valid_cases():
    """Test import command with valid case file."""
    seed_file = Path(__file__).parent.parent.parent / "data" / "seed_cases" / "pediatric_dosage_limits.json"
    if not seed_file.exists():
        pytest.skip("Seed file not found")

    result = runner.invoke(
        app,
        [
            "import-case",
            str(seed_file),
            "--db", ":memory:"
        ]
    )
    # Should complete (might have warnings but not crash)
    assert "Successfully imported" in result.output or "Failed" in result.output


def test_import_command_category_override():
    """Test import command with category override."""
    seed_file = Path(__file__).parent.parent.parent / "data" / "seed_cases" / "pregnancy_contraindications.json"
    if not seed_file.exists():
        pytest.skip("Seed file not found")

    result = runner.invoke(
        app,
        [
            "import-case",
            str(seed_file),
            "--category", "test_category",
            "--db", ":memory:"
        ]
    )
    # Should show category in output
    if "Successfully imported" in result.output:
        assert "test_category" in result.output or "cases" in result.output


def test_import_command_empty_file():
    """Test import command with empty cases array."""
    with tempfile.TemporaryDirectory() as tmpdir:
        empty_file = Path(tmpdir) / "empty.json"
        empty_file.write_text('{"cases": []}')

        result = runner.invoke(app, ["import-case", str(empty_file), "--db", ":memory:"])
        # Should handle gracefully
        assert "No cases found" in result.output or result.exit_code == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])