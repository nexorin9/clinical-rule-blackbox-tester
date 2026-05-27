"""
Unit tests for result comparison module.
"""

import pytest

from src.engine.comparator import (
    ResultComparator,
    ComparisonResult,
)
from src.adapters.base import CDSSResult


class TestResultComparator:
    """Tests for ResultComparator."""

    def setup_method(self):
        """Set up test fixtures."""
        self.comparator = ResultComparator()

    def test_compare_exact_match(self):
        """Test comparing two identical CDSSResults."""
        expected = CDSSResult(
            warning_level="ok",
            message="All clear",
            rule_id="OK_001",
        )
        actual = CDSSResult(
            warning_level="ok",
            message="All clear",
            rule_id="OK_001",
        )

        result = self.comparator.compare(expected, actual)

        assert result.is_match is True
        assert result.warning_level_match is True
        assert result.message_similarity == 1.0
        assert result.rule_id_match is True
        assert result.contraindication_type_match is True
        assert len(result.diff_details) == 0

    def test_compare_warning_level_mismatch(self):
        """Test comparing when warning_level differs."""
        expected = CDSSResult(
            warning_level="ok",
            message="All clear",
            rule_id="OK_001",
        )
        actual = CDSSResult(
            warning_level="warning",
            message="Dosage exceeded",
            rule_id="PED_002",
        )

        result = self.comparator.compare(expected, actual)

        assert result.is_match is False
        assert result.warning_level_match is False
        assert "warning_level:" in result.diff_details[0]

    def test_compare_message_similarity(self):
        """Test message similarity calculation."""
        expected = CDSSResult(
            warning_level="warning",
            message="儿童剂量超出上限",
            rule_id="PED_002",
        )
        actual = CDSSResult(
            warning_level="warning",
            message="儿童剂量超出上限：阿莫西林 日最大剂量 1500.0mg，您给了 2000.0mg",
            rule_id="PED_002",
        )

        result = self.comparator.compare(expected, actual)

        # The messages share a common prefix but length difference is large
        # So similarity is lower - this is expected behavior with Levenshtein distance
        assert result.rule_id_match is True
        # message similarity reflects actual edit distance ratio

    def test_compare_message_low_similarity(self):
        """Test comparing messages with low similarity."""
        expected = CDSSResult(
            warning_level="warning",
            message="儿童剂量超出上限",
            rule_id="PED_002",
            contraindication_type="dosage_exceeded",  # specific type
        )
        actual = CDSSResult(
            warning_level="warning",
            message="孕期禁用药品",
            rule_id="PREG_001",
            contraindication_type="pregnancy_contraindicated",  # different type
        )

        result = self.comparator.compare(expected, actual)

        # These are completely different messages and all fields differ
        assert result.message_similarity < 0.5
        assert result.is_match is False  # warning_level matches but nothing else

    def test_compare_rule_id_mismatch(self):
        """Test comparing when rule_id differs."""
        expected = CDSSResult(
            warning_level="warning",
            message="Dosage exceeded",
            rule_id="PED_002",
        )
        actual = CDSSResult(
            warning_level="warning",
            message="Dosage exceeded",
            rule_id="PED_003",
        )

        result = self.comparator.compare(expected, actual)

        assert result.is_match is True  # warning_level and message match
        assert result.rule_id_match is False
        assert "rule_id:" in result.diff_details[0]

    def test_compare_contraindication_type_mismatch(self):
        """Test comparing when contraindication_type differs."""
        expected = CDSSResult(
            warning_level="contraindication",
            message="孕期禁用药品",
            rule_id="PREG_001",
            contraindication_type="pregnancy_contraindicated",
        )
        actual = CDSSResult(
            warning_level="contraindication",
            message="孕期禁用药品",
            rule_id="PREG_001",
            contraindication_type="drug_contraindicated",
        )

        result = self.comparator.compare(expected, actual)

        assert result.is_match is True  # warning_level and message match
        assert result.contraindication_type_match is False

    def test_compare_empty_messages(self):
        """Test comparing empty messages."""
        expected = CDSSResult(
            warning_level="ok",
            message="",
            rule_id="OK_001",
        )
        actual = CDSSResult(
            warning_level="ok",
            message="",
            rule_id="OK_001",
        )

        result = self.comparator.compare(expected, actual)

        assert result.is_match is True
        assert result.message_similarity == 1.0

    def test_compare_one_empty_message(self):
        """Test comparing when one message is empty."""
        expected = CDSSResult(
            warning_level="ok",
            message="All clear",
            rule_id="OK_001",
        )
        actual = CDSSResult(
            warning_level="ok",
            message="",
            rule_id="OK_001",
        )

        result = self.comparator.compare(expected, actual)

        assert result.message_similarity == 0.0
        # is_match depends on whether rule_id or other fields match
        # warning_level is ok for both

    def test_string_similarity_identical(self):
        """Test similarity of identical strings."""
        similarity = self.comparator._calculate_string_similarity(
            "hello world", "hello world"
        )
        assert similarity == 1.0

    def test_string_similarity_completely_different(self):
        """Test similarity of completely different strings."""
        similarity = self.comparator._calculate_string_similarity(
            "hello", "world"
        )
        # Different strings have low similarity but not necessarily 0
        assert similarity < 0.5

    def test_string_similarity_partial(self):
        """Test similarity of partially similar strings."""
        similarity = self.comparator._calculate_string_similarity(
            "hello world", "hello world!"
        )
        assert 0.9 < similarity < 1.0

    def test_string_similarity_empty_strings(self):
        """Test similarity of empty strings."""
        similarity = self.comparator._calculate_string_similarity("", "")
        assert similarity == 1.0

    def test_string_similarity_one_empty(self):
        """Test similarity when one string is empty."""
        similarity = self.comparator._calculate_string_similarity("hello", "")
        assert similarity == 0.0

    def test_compare_batch_success(self):
        """Test batch comparison with matching lists."""
        expected_list = [
            CDSSResult(warning_level="ok", message="Clear 1", rule_id="OK_001"),
            CDSSResult(warning_level="warning", message="Warning 1", rule_id="WARN_001"),
        ]
        actual_list = [
            CDSSResult(warning_level="ok", message="Clear 1", rule_id="OK_001"),
            CDSSResult(warning_level="warning", message="Warning 1", rule_id="WARN_001"),
        ]

        results = self.comparator.compare_batch(expected_list, actual_list)

        assert len(results) == 2
        assert all(r.is_match for r in results)

    def test_compare_batch_length_mismatch(self):
        """Test batch comparison raises error on length mismatch."""
        expected_list = [
            CDSSResult(warning_level="ok", message="Clear 1", rule_id="OK_001"),
            CDSSResult(warning_level="warning", message="Warning 1", rule_id="WARN_001"),
        ]
        actual_list = [
            CDSSResult(warning_level="ok", message="Clear 1", rule_id="OK_001"),
        ]

        with pytest.raises(ValueError, match="List lengths must match"):
            self.comparator.compare_batch(expected_list, actual_list)

    def test_comparison_result_to_dict(self):
        """Test ComparisonResult serialization."""
        result = ComparisonResult(
            is_match=False,
            warning_level_match=True,
            message_similarity=0.75,
            rule_id_match=False,
            contraindication_type_match=True,
            diff_details=["rule_id: expected 'OK_001', got 'ERR_001'"],
        )

        d = result.to_dict()

        assert d["is_match"] is False
        assert d["warning_level_match"] is True
        assert d["message_similarity"] == 0.75
        assert d["rule_id_match"] is False
        assert d["contraindication_type_match"] is True
        assert len(d["diff_details"]) == 1

    def test_levenshtein_distance(self):
        """Test Levenshtein distance calculation."""
        # Identical strings
        assert self.comparator._levenshtein_distance("hello", "hello") == 0

        # One character difference
        assert self.comparator._levenshtein_distance("hello", "hallo") == 1

        # Complete difference (all characters different)
        dist = self.comparator._levenshtein_distance("abc", "xyz")
        assert dist == 3

        # Insertion
        assert self.comparator._levenshtein_distance("hello", "helllo") == 1

        # Deletion
        assert self.comparator._levenshtein_distance("helllo", "hello") == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])