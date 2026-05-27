"""
CLI commands for clinical-rule-blackbox-tester.
Provides Typer-based command-line interface.
"""

import sys
from pathlib import Path
from typing import List, Optional
import json

import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress

# Add project root to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.case_library.reader import (
    read_cases_from_file,
    CaseReadError,
    CaseFormatError,
    TestCase,
    validate_case
)
from src.case_library.manager import CaseManager, CaseManagerError, get_default_manager
from src.engine.executor import ExecutionSummary, ExecutionResult, ExecutionStatus
from src.reporter.json_report import JsonReportGenerator
from src.reporter.html_report import HtmlReportGenerator

app = typer.Typer(
    name="clinical-rule-blackbox-tester",
    help="Clinical Rule Black Box Tester - HIS/CDSS rule regression testing tool",
    add_completion=False
)

__version__ = "0.1.0"


def version_callback(value: bool):
    """Eagerly handle --version flag."""
    if value:
        console.print(f"clinical-rule-blackbox-tester version {__version__}")
        raise typer.Exit(code=0)


console = Console()


@app.command("import-case")
def import_case(
    file_path: str = typer.Argument(..., help="Path to JSON or YAML file containing test cases"),
    format: Optional[str] = typer.Option(None, "--format", "-f", help="File format: json or yaml (auto-detected if not specified)"),
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Category to assign to imported cases"),
    manager_db: Optional[str] = typer.Option(None, "--db", help="Path to SQLite database (uses default if not specified)")
):
    """
    Import test cases from a JSON or YAML file into the case library.

    Examples:

        clinical-rule-blackbox-tester import-case cases.json

        clinical-rule-blackbox-tester import-case cases.yaml --format yaml

        clinical-rule-blackbox-tester import-case cases.json --category "pediatric_dosage"
    """
    # Resolve database path
    if manager_db:
        manager = CaseManager(db_path=manager_db)
    else:
        manager = get_default_manager()

    # Read and parse file
    console.print(f"[cyan]Reading cases from: {file_path}[/cyan]")

    try:
        cases = read_cases_from_file(file_path, format=format)
    except (CaseReadError, CaseFormatError) as e:
        console.print(f"[red]Error reading file: {e}[/red]")
        raise typer.Exit(code=1)

    if not cases:
        console.print("[yellow]No cases found in file.[/yellow]")
        return

    # Override category if specified
    if category:
        for case in cases:
            case.category = category

    # Validate and import
    success_count = 0
    fail_count = 0
    validation_errors: List[str] = []

    with Progress() as progress:
        task = progress.add_task("[green]Importing cases...", total=len(cases))

        for case in cases:
            # Validate case
            issues = validate_case(case)
            if issues:
                fail_count += 1
                validation_errors.append(f"  - {case.title or case.id or 'unknown'}: {', '.join(issues)}")
                progress.advance(task)
                continue

            # Attempt import
            try:
                manager.add_case(case)
                success_count += 1
            except CaseManagerError as e:
                fail_count += 1
                validation_errors.append(f"  - {case.title or case.id or 'unknown'}: {e}")

            progress.advance(task)

    # Report results
    console.print()
    console.print(f"[green]Successfully imported: {success_count} cases[/green]")

    if fail_count > 0:
        console.print(f"[red]Failed to import: {fail_count} cases[/red]")
        console.print()
        console.print("[yellow]Validation/Import Errors:[/yellow]")
        for error in validation_errors[:20]:  # Limit to first 20 errors
            console.print(error)
        if len(validation_errors) > 20:
            console.print(f"  ... and {len(validation_errors) - 20} more errors")

    # Print statistics
    stats = manager.get_statistics()
    console.print()
    console.print(f"[cyan]Case Library Statistics:[/cyan]")
    console.print(f"  Total cases: {stats['total_cases']}")
    for cat, count in stats['by_category'].items():
        console.print(f"    - {cat}: {count}")


@app.command("report")
def report(
    execution_id: Optional[str] = typer.Argument(None, help="Execution ID to generate report for (or path to JSON results file)"),
    format: str = typer.Option("json", "--format", "-f", help="Report format: json or html"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Output file path (auto-generated if not specified)"),
    results_file: Optional[str] = typer.Option(None, "--results-file", help="Path to JSON file containing execution results")
):
    """
    Generate a report from execution results.

    Examples:

        clinical-rule-blackbox-tester report exec-001 --format json

        clinical-rule-blackbox-tester report results.json --format html --output report.html

        clinical-rule-blackbox-tester report --results-file results.json --format html
    """
    # Determine the results source
    if results_file:
        results_path = Path(results_file)
        if not results_path.exists():
            console.print(f"[red]Results file not found: {results_file}[/red]")
            raise typer.Exit(code=1)

        # Load results from JSON file
        try:
            with open(results_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            console.print(f"[red]Invalid JSON in results file: {e}[/red]")
            raise typer.Exit(code=1)

        # Reconstruct ExecutionSummary from loaded data
        results_list = []
        for r in data.get("results", []):
            results_list.append(ExecutionResult(
                case_id=r.get("case_id"),
                case_title=r.get("case_title", ""),
                status=ExecutionStatus(r.get("status", "error")),
                expected_output=r.get("expected_output"),
                actual_output=r.get("actual_output"),
                duration_ms=r.get("duration_ms", 0.0),
                error_message=r.get("error_message"),
            ))

        execution_summary = ExecutionSummary(
            total=data.get("total", 0),
            passed=data.get("passed", 0),
            failed=data.get("failed", 0),
            errors=data.get("errors", 0),
            total_duration_ms=data.get("total_duration_ms", 0.0),
            results=results_list,
        )
    elif execution_id:
        console.print(f"[yellow]Loading results for execution: {execution_id}[/yellow]")
        console.print("[yellow]Note: Loading from database not yet implemented, use --results-file instead[/yellow]")
        raise typer.Exit(code=1)
    else:
        console.print("[red]Either execution_id or --results-file is required[/red]")
        raise typer.Exit(code=1)

    # Determine output path
    if output:
        output_path = Path(output)
    else:
        # Auto-generate output path
        timestamp = execution_summary.total_duration_ms
        filename = f"report_{int(timestamp)}.{'json' if format == 'json' else 'html'}"
        output_path = Path("outputs") / filename
        output_path.parent.mkdir(exist_ok=True)

    # Generate report
    if format == "json":
        generator = JsonReportGenerator()
        report_data = generator.generate(execution_summary)
        generator.write_report(report_data, str(output_path))
    else:  # html
        generator = HtmlReportGenerator()
        generator.generate_and_write(execution_summary, str(output_path))

    # Report success
    console.print()
    console.print(f"[green]Report generated successfully![/green]")
    console.print(f"  Path: {output_path}")
    console.print(f"  Defects: {execution_summary.failed + execution_summary.errors}")


@app.command("run")
def run(
    cases: str = typer.Option("all", "--cases", "-c", help="Case IDs to execute (comma-separated or 'all')"),
    adapter: str = typer.Option("his_mock", "--adapter", "-a", help="Adapter name to use"),
    format: str = typer.Option("json", "--format", "-f", help="Report format: json or html"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Output file path"),
    manager_db: Optional[str] = typer.Option(None, "--db", help="Path to SQLite database")
):
    """
    Execute test cases from the case library.

    Examples:

        clinical-rule-blackbox-tester run --cases all

        clinical-rule-blackbox-tester run --cases 1,2,3 --adapter his_mock

        clinical-rule-blackbox-tester run --cases all --format html --output report.html
    """
    import time
    from src.adapters.his_mock import HisMockAdapter
    from src.adapters.registry import AdapterRegistry
    from src.engine.executor import BlackBoxExecutor
    from src.engine.comparator import ResultComparator
    from src.engine.history import ExecutionHistoryManager

    # Resolve database path
    if manager_db:
        manager = CaseManager(db_path=manager_db)
        history_mgr = ExecutionHistoryManager(db_path=manager_db)
    else:
        manager = get_default_manager()
        history_mgr = ExecutionHistoryManager()

    # Get adapter
    registry = AdapterRegistry()
    try:
        selected_adapter = registry.get_adapter(adapter)
    except ValueError:
        console.print(f"[yellow]Adapter '{adapter}' not found, using HisMockAdapter[/yellow]")
        selected_adapter = HisMockAdapter()

    # Get cases
    if cases == "all":
        result = manager.list_cases(page=1, page_size=1000)
        items = result.get("items", [])
        test_cases = [manager.get_case(item.id) for item in items]
    else:
        case_ids = [cid.strip() for cid in cases.split(",")]
        test_cases = []
        for cid in case_ids:
            try:
                case = manager.get_case(int(cid))
                test_cases.append(case)
            except (ValueError, TypeError) as e:
                console.print(f"[red]Invalid case ID: {cid}[/red]")

    if not test_cases:
        console.print("[yellow]No cases to execute.[/yellow]")
        return

    # Execute
    console.print(f"[cyan]Executing {len(test_cases)} cases with adapter: {adapter}[/cyan]")

    start_time = time.time()
    executor = BlackBoxExecutor()

    with Progress() as progress:
        task = progress.add_task("[green]Executing cases...", total=len(test_cases))

        def callback(executed, total):
            progress.update(task, completed=executed)

        results = executor.execute_batch(test_cases, selected_adapter, progress_callback=callback)

    duration = time.time() - start_time

    # Compare results
    comparator = ResultComparator()
    comparison_results = []
    for result in results.results:
        if result.expected_output and result.actual_output:
            cmp_result = comparator.compare(result.expected_output, result.actual_output)
            comparison_results.append(cmp_result)
        else:
            comparison_results.append(None)

    # Save to history
    execution_id = f"exec-{int(time.time() * 1000)}"
    history_mgr.save_execution(
        execution_id=execution_id,
        case_id=results.results[0].case_id if results.results else "",
        case_title=results.results[0].case_title if results.results else "",
        result_status=results.results[0].status,
        expected_output=results.results[0].expected_output,
        actual_output=results.results[0].actual_output,
        duration_ms=results.total_duration_ms,
        error_message=results.results[0].error_message,
        adapter_name=adapter
    )

    # Generate report
    output_path = Path(output) if output else None
    if not output_path:
        timestamp = int(time.time() * 1000)
        filename = f"report_{timestamp}.{'json' if format == 'json' else 'html'}"
        output_path = Path("outputs") / filename
        output_path.parent.mkdir(exist_ok=True)

    if format == "json":
        generator = JsonReportGenerator()
        report_data = generator.generate(results)
        generator.write_report(report_data, str(output_path))
    else:
        generator = HtmlReportGenerator()
        generator.generate_and_write(results, str(output_path))

    # Print summary
    console.print()
    console.print(f"[green]Execution completed![/green]")
    console.print(f"  Total: {results.total}")
    console.print(f"  Passed: {results.passed}")
    console.print(f"  Failed: {results.failed}")
    console.print(f"  Errors: {results.errors}")
    console.print(f"  Duration: {duration:.2f}s")
    console.print(f"  Report: {output_path}")


@app.command("list")
def list_cases(
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Filter by category"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Filter by tags (comma-separated)"),
    page: int = typer.Option(1, "--page", "-p", help="Page number"),
    size: int = typer.Option(20, "--size", "-s", help="Page size"),
    order: str = typer.Option("desc", "--order", "-o", help="Sort order: asc or desc"),
    manager_db: Optional[str] = typer.Option(None, "--db", help="Path to SQLite database")
):
    """
    List test cases from the case library.

    Examples:

        clinical-rule-blackbox-tester list

        clinical-rule-blackbox-tester list --category pediatric_dosage

        clinical-rule-blackbox-tester list --tags drug,interaction --page 2
    """
    # Resolve database path
    if manager_db:
        manager = CaseManager(db_path=manager_db)
    else:
        manager = get_default_manager()

    # Parse tags
    tag_list = None
    if tags:
        tag_list = [t.strip() for t in tags.split(",")]

    # Query cases
    cases_result = manager.list_cases(
        category=category,
        tags=tag_list,
        page=page,
        page_size=size,
        order_by="created_at",
        order_desc=True if order == "desc" else False
    )
    items = cases_result.get("items", [])

    if not items:
        console.print("[yellow]No cases found.[/yellow]")
        return

    # Display table
    table = Table(title="Test Cases")
    table.add_column("ID", style="cyan")
    table.add_column("Title", style="white")
    table.add_column("Category", style="green")
    table.add_column("Tags", style="yellow")
    table.add_column("Created", style="blue")

    for item in items:
        case = item
        if case:
            tags_str = ",".join(case.tags) if case.tags else "-"
            created = case.created_at.strftime("%Y-%m-%d") if case.created_at else "-"
            table.add_row(
                str(case.id),
                case.title or "-",
                case.category or "-",
                tags_str,
                created
            )

    console.print(table)
    console.print(f"\n[cyan]Page {page}, showing {len(items)} of {cases_result.get('total', size)} total[/cyan]")


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        help="Show version and exit",
        is_eager=True,
        callback=version_callback,
    )
):
    """
    Clinical Rule Black Box Tester

    A black-box regression testing tool for HIS/CDSS rule engines.
    Information department can import standardized test cases and
    batch-verify rule changes without reading code.
    """
    pass


if __name__ == "__main__":
    app()