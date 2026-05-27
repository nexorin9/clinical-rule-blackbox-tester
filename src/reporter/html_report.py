"""
HTML format visualization report generator.
Generates printable HTML reports with charts and interactive tables.
"""

import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..engine.executor import ExecutionSummary, ExecutionResult, ExecutionStatus
from ..engine.comparator import ComparisonResult


class HtmlReportGenerator:
    """
    Generator for HTML format visualization reports.

    Produces HTML reports with:
    - Execution summary (pass/fail/error counts with pie chart)
    - Searchable/sortable defects table
    - Collapsible detail panels
    - Responsive layout optimized for print
    """

    def __init__(self, template_dir: Optional[str] = None):
        """
        Initialize the HTML report generator.

        Args:
            template_dir: Path to templates directory. Defaults to templates/ in project root.
        """
        if template_dir is None:
            template_dir = str(Path(__file__).parent.parent / "templates")
        self.template_dir = template_dir

        self.env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(['html', 'xml']),
        )

    def generate(
        self,
        execution_summary: ExecutionSummary,
        comparison_results: Optional[List[ComparisonResult]] = None
    ) -> str:
        """
        Generate an HTML report from execution results.

        Args:
            execution_summary: Summary statistics from execution
            comparison_results: Optional list of comparison results for detailed diff

        Returns:
            HTML string for the complete report
        """
        # Prepare defect list
        defects = []

        for result in execution_summary.results:
            if result.status == ExecutionStatus.PASS:
                continue

            # Build diff description
            diff_description = ""
            if comparison_results:
                for comp in comparison_results:
                    if not comp.is_match:
                        diff_description = "; ".join(comp.diff_details)
                        break

            if not diff_description:
                if result.status == ExecutionStatus.FAIL:
                    diff_description = f"结果不匹配：预期 {result.expected_output}，实际 {result.actual_output}"
                elif result.status == ExecutionStatus.ERROR:
                    diff_description = f"执行错误：{result.error_message}"

            defects.append({
                "case_id": result.case_id,
                "case_title": result.case_title,
                "expected_output": result.expected_output or {},
                "actual_output": result.actual_output or {},
                "diff_description": diff_description,
                "execution_duration_ms": result.duration_ms,
                "error_message": result.error_message,
            })

        # Prepare summary data
        summary = {
            "total": execution_summary.total,
            "passed": execution_summary.passed,
            "failed": execution_summary.failed,
            "errors": execution_summary.errors,
            "pass_rate": execution_summary.passed / execution_summary.total
            if execution_summary.total > 0 else 0.0,
            "total_duration_ms": execution_summary.total_duration_ms,
        }

        # Render template
        template = self.env.get_template("report_template.html")

        return template.render(
            summary=summary,
            defects=defects,
            timestamp=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            uid=str(uuid.uuid4())[:8],  # For cache busting
        )

    def write_report(
        self,
        html_content: str,
        output_path: str
    ) -> None:
        """
        Write HTML report to a file.

        Args:
            html_content: HTML string from generate()
            output_path: Path to write the HTML file

        Raises:
            IOError: If file cannot be written
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def generate_and_write(
        self,
        execution_summary: ExecutionSummary,
        output_path: str,
        comparison_results: Optional[List[ComparisonResult]] = None
    ) -> None:
        """
        Generate and write HTML report in one call.

        Args:
            execution_summary: Summary statistics from execution
            output_path: Path to write the HTML file
            comparison_results: Optional list of comparison results
        """
        html = self.generate(execution_summary, comparison_results)
        self.write_report(html, output_path)