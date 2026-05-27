"""
JSON format defect report generator.
Outputs structured JSON reports for execution results.
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..engine.executor import ExecutionSummary, ExecutionResult, ExecutionStatus
from ..engine.comparator import ComparisonResult


@dataclass
class DefectEntry:
    """
    A single defect entry in the report.

    Attributes:
        case_id: Test case identifier
        case_title: Human-readable test case title
        input_data: Input data for the test case
        expected_output: Expected CDSS result
        actual_output: Actual CDSS result from execution
        diff_description: Description of the difference
        execution_duration_ms: How long the execution took
        error_message: Error message if execution failed
    """
    case_id: Optional[str]
    case_title: str
    input_data: Dict[str, Any]
    expected_output: Dict[str, Any]
    actual_output: Dict[str, Any]
    diff_description: str
    execution_duration_ms: float
    error_message: Optional[str] = None


@dataclass
class ReportSummary:
    """
    Summary section of the report.

    Attributes:
        total: Total number of test cases
        passed: Number of passing test cases
        failed: Number of failing test cases
        errors: Number of errors
        pass_rate: Pass rate as a percentage
        total_duration_ms: Total execution time in milliseconds
        execution_timestamp: When the execution started
    """
    total: int
    passed: int
    failed: int
    errors: int
    pass_rate: float
    total_duration_ms: float
    execution_timestamp: str


@dataclass
class DefectReport:
    """
    Complete defect report structure.

    Attributes:
        summary: Execution summary statistics
        defects: List of defect entries
        timestamp: Report generation timestamp
        report_version: Report format version
    """
    summary: ReportSummary
    defects: List[DefectEntry] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    report_version: str = "1.0.0"


class JsonReportGenerator:
    """
    Generator for JSON format defect reports.

    Produces structured JSON reports that can be:
    - Parsed by external systems (OA workflows, dashboards)
    - Used for further analysis or integration
    - Stored as audit records
    """

    def generate(
        self,
        execution_summary: ExecutionSummary,
        comparison_results: Optional[List[ComparisonResult]] = None,
        include_inputs: bool = True
    ) -> Dict[str, Any]:
        """
        Generate a JSON report from execution results.

        Args:
            execution_summary: Summary statistics from execution
            comparison_results: Optional list of comparison results for detailed diff
            include_inputs: Whether to include input data in the report

        Returns:
            Dictionary representing the complete report
        """
        # Build summary
        summary = ReportSummary(
            total=execution_summary.total,
            passed=execution_summary.passed,
            failed=execution_summary.failed,
            errors=execution_summary.errors,
            pass_rate=execution_summary.passed / execution_summary.total
            if execution_summary.total > 0 else 0.0,
            total_duration_ms=execution_summary.total_duration_ms,
            execution_timestamp=datetime.utcnow().isoformat(),
        )

        # Build defect entries
        defects: List[DefectEntry] = []

        for result in execution_summary.results:
            # Only include non-passing results as defects
            if result.status == ExecutionStatus.PASS:
                continue

            # Build diff description from comparison result if available
            diff_description = ""
            if comparison_results:
                # Find matching comparison result by case_id
                for comp in comparison_results:
                    if not comp.is_match:
                        diff_description = "; ".join(comp.diff_details)
                        break

            # If no comparison result or still no diff description
            if not diff_description:
                if result.status == ExecutionStatus.FAIL:
                    diff_description = f"Result mismatch: expected {result.expected_output}, got {result.actual_output}"
                elif result.status == ExecutionStatus.ERROR:
                    diff_description = f"Execution error: {result.error_message}"

            defect = DefectEntry(
                case_id=result.case_id,
                case_title=result.case_title,
                input_data={} if not include_inputs else result.expected_output or {},
                expected_output=result.expected_output or {},
                actual_output=result.actual_output or {},
                diff_description=diff_description,
                execution_duration_ms=result.duration_ms,
                error_message=result.error_message,
            )
            defects.append(defect)

        # Build complete report
        report = DefectReport(
            summary=summary,
            defects=defects,
        )

        return self._report_to_dict(report)

    def _report_to_dict(self, report: DefectReport) -> Dict[str, Any]:
        """Convert DefectReport to dictionary for JSON serialization."""
        return {
            "summary": {
                "total": report.summary.total,
                "passed": report.summary.passed,
                "failed": report.summary.failed,
                "errors": report.summary.errors,
                "pass_rate": round(report.summary.pass_rate, 4),
                "total_duration_ms": round(report.summary.total_duration_ms, 2),
                "execution_timestamp": report.summary.execution_timestamp,
            },
            "defects": [
                {
                    "case_id": d.case_id,
                    "case_title": d.case_title,
                    "input_data": d.input_data,
                    "expected_output": d.expected_output,
                    "actual_output": d.actual_output,
                    "diff_description": d.diff_description,
                    "execution_duration_ms": round(d.execution_duration_ms, 2),
                    "error_message": d.error_message,
                }
                for d in report.defects
            ],
            "timestamp": report.timestamp,
            "report_version": report.report_version,
        }

    def write_report(
        self,
        report: Dict[str, Any],
        output_path: str
    ) -> None:
        """
        Write report to a JSON file.

        Args:
            report: Report dictionary from generate()
            output_path: Path to write the JSON file

        Raises:
            IOError: If file cannot be written
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

    def generate_from_file(
        self,
        execution_results_path: str,
        output_path: str,
        include_inputs: bool = True
    ) -> None:
        """
        Generate report by loading execution results from a JSON file.

        Args:
            execution_results_path: Path to JSON file with ExecutionSummary
            output_path: Path to write the report
            include_inputs: Whether to include input data

        Raises:
            FileNotFoundError: If execution results file not found
            json.JSONDecodeError: If file is not valid JSON
        """
        with open(execution_results_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Reconstruct ExecutionSummary from saved data
        results = [
            ExecutionResult(
                case_id=r.get("case_id"),
                case_title=r.get("case_title", ""),
                status=ExecutionStatus(r.get("status", "error")),
                expected_output=r.get("expected_output"),
                actual_output=r.get("actual_output"),
                duration_ms=r.get("duration_ms", 0.0),
                error_message=r.get("error_message"),
            )
            for r in data.get("results", [])
        ]

        summary = ExecutionSummary(
            total=data.get("total", 0),
            passed=data.get("passed", 0),
            failed=data.get("failed", 0),
            errors=data.get("errors", 0),
            total_duration_ms=data.get("total_duration_ms", 0.0),
            results=results,
        )

        report = self.generate(summary, include_inputs=include_inputs)
        self.write_report(report, output_path)