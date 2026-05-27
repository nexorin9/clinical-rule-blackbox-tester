"""
Result comparison module for comparing expected vs actual CDSS results.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from ..adapters.base import CDSSResult


@dataclass
class ComparisonResult:
    """
    Result of comparing expected vs actual CDSS output.

    Attributes:
        is_match: True if expected matches actual
        warning_level_match: True if warning levels match exactly
        message_similarity: Similarity score for messages (0.0-1.0)
        rule_id_match: True if rule_ids match
        contraindication_type_match: True if contraindication types match
        diff_details: List of differences found
    """
    is_match: bool
    warning_level_match: bool
    message_similarity: float = 0.0
    rule_id_match: bool = False
    contraindication_type_match: bool = False
    diff_details: List[str] = None

    def __post_init__(self):
        if self.diff_details is None:
            self.diff_details = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_match": self.is_match,
            "warning_level_match": self.warning_level_match,
            "message_similarity": self.message_similarity,
            "rule_id_match": self.rule_id_match,
            "contraindication_type_match": self.contraindication_type_match,
            "diff_details": self.diff_details,
        }


class ResultComparator:
    """
    Comparator for expected vs actual CDSS rule engine results.

    Compares warning_level (exact match), message (similarity match),
    rule_id (exact match), and contraindication_type (exact match).
    """

    # Maximum edit distance for considering messages "similar"
    MESSAGE_EDIT_DISTANCE_THRESHOLD = 20

    def compare(
        self,
        expected: CDSSResult,
        actual: CDSSResult
    ) -> ComparisonResult:
        """
        Compare expected CDSSResult against actual CDSSResult.

        Args:
            expected: Expected CDSSResult from test case
            actual: Actual CDSSResult from adapter execution

        Returns:
            ComparisonResult with match details and diff descriptions
        """
        diff_details: List[str] = []

        # Compare warning_level (exact match)
        warning_level_match = expected.warning_level == actual.warning_level
        if not warning_level_match:
            diff_details.append(
                f"warning_level: expected '{expected.warning_level}', "
                f"got '{actual.warning_level}'"
            )

        # Compare message (similarity match)
        message_similarity = self._calculate_string_similarity(
            expected.message, actual.message
        )
        # Consider it a match if similarity is high enough
        message_match = message_similarity >= 0.8
        if not message_match:
            diff_details.append(
                f"message: expected '{expected.message}', "
                f"got '{actual.message}' (similarity: {message_similarity:.2f})"
            )

        # Compare rule_id (exact match)
        rule_id_match = expected.rule_id == actual.rule_id
        if not rule_id_match:
            diff_details.append(
                f"rule_id: expected '{expected.rule_id}', "
                f"got '{actual.rule_id}'"
            )

        # Compare contraindication_type (exact match)
        contraindication_type_match = (
            expected.contraindication_type == actual.contraindication_type
        )
        if not contraindication_type_match:
            diff_details.append(
                f"contraindication_type: expected '{expected.contraindication_type}', "
                f"got '{actual.contraindication_type}'"
            )

        # Overall match: warning_level must match, other fields can be partial
        is_match = warning_level_match and (
            message_match or rule_id_match or contraindication_type_match
        )

        return ComparisonResult(
            is_match=is_match,
            warning_level_match=warning_level_match,
            message_similarity=message_similarity,
            rule_id_match=rule_id_match,
            contraindication_type_match=contraindication_type_match,
            diff_details=diff_details,
        )

    def _calculate_string_similarity(
        self,
        s1: str,
        s2: str
    ) -> float:
        """
        Calculate similarity between two strings using Levenshtein distance.

        Args:
            s1: First string
            s2: Second string

        Returns:
            Similarity score from 0.0 (completely different) to 1.0 (identical)
        """
        if not s1 and not s2:
            return 1.0
        if not s1 or not s2:
            return 0.0

        # Calculate Levenshtein distance
        distance = self._levenshtein_distance(s1, s2)

        # Convert to similarity score
        max_len = max(len(s1), len(s2))
        if max_len == 0:
            return 1.0

        return 1.0 - (distance / max_len)

    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """
        Calculate Levenshtein edit distance between two strings.

        Args:
            s1: First string
            s2: Second string

        Returns:
            Edit distance (number of operations to transform s1 to s2)
        """
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)

        if len(s2) == 0:
            return len(s1)

        # Use two rows instead of full matrix for memory efficiency
        previous_row = list(range(len(s2) + 1))
        current_row = [0] * (len(s2) + 1)

        for i, char1 in enumerate(s1):
            current_row[0] = i + 1
            for j, char2 in enumerate(s2):
                # cost of insertion, deletion, or substitution
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (char1 != char2)
                current_row[j + 1] = min(insertions, deletions, substitutions)
            previous_row, current_row = current_row, previous_row

        return previous_row[len(s2)]

    def compare_batch(
        self,
        expected_list: List[CDSSResult],
        actual_list: List[CDSSResult]
    ) -> List[ComparisonResult]:
        """
        Compare a batch of expected vs actual results.

        Args:
            expected_list: List of expected CDSSResults
            actual_list: List of actual CDSSResults

        Returns:
            List of ComparisonResults (aligned by index)

        Raises:
            ValueError: If list lengths don't match
        """
        if len(expected_list) != len(actual_list):
            raise ValueError(
                f"List lengths must match: expected {len(expected_list)}, "
                f"got {len(actual_list)}"
            )

        return [
            self.compare(expected, actual)
            for expected, actual in zip(expected_list, actual_list)
        ]