"""
Black-box execution engine for batch test case execution.
"""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from ..adapters.base import AdapterBase, CDSSResult
from ..case_library.reader import TestCase


class ExecutionStatus(str, Enum):
    """Result status of a single case execution."""
    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"


@dataclass
class ExecutionResult:
    """Result of executing a single test case."""
    case_id: Optional[str]
    case_title: str
    status: ExecutionStatus
    expected_output: Optional[Dict[str, Any]] = None
    actual_output: Optional[Dict[str, Any]] = None
    duration_ms: float = 0.0
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "case_title": self.case_title,
            "status": self.status.value,
            "expected_output": self.expected_output,
            "actual_output": self.actual_output,
            "duration_ms": self.duration_ms,
            "error_message": self.error_message,
        }


@dataclass
class ExecutionSummary:
    """Summary of a batch execution run."""
    total: int
    passed: int
    failed: int
    errors: int
    total_duration_ms: float
    results: List[ExecutionResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total": self.total,
            "passed": self.passed,
            "failed": self.failed,
            "errors": self.errors,
            "total_duration_ms": self.total_duration_ms,
            "pass_rate": self.passed / self.total if self.total > 0 else 0.0,
        }


class BlackBoxExecutor:
    """
    Black-box execution engine for HIS/CDSS rule engine testing.

    Executes test cases against an adapter and records results.
    Supports concurrent execution with configurable parallelism.
    """

    def __init__(self, progress_callback: Optional[Callable[[int, int], None]] = None):
        """
        Initialize the executor.

        Args:
            progress_callback: Optional callback(completed, total) for progress updates
        """
        self.progress_callback = progress_callback

    def _execute_single(
        self,
        test_case: TestCase,
        adapter: AdapterBase
    ) -> ExecutionResult:
        """Execute a single test case and return the result."""
        start_time = time.perf_counter()

        try:
            actual_result = adapter.execute(test_case)

            duration_ms = (time.perf_counter() - start_time) * 1000

            # Determine status based on expected vs actual
            status = ExecutionStatus.PASS
            expected_output = test_case.expected_output

            if expected_output:
                expected_level = expected_output.get("warning_level", "ok")
                actual_level = actual_result.warning_level

                if expected_level != actual_level:
                    status = ExecutionStatus.FAIL

            return ExecutionResult(
                case_id=test_case.id,
                case_title=test_case.title,
                status=status,
                expected_output=expected_output,
                actual_output=actual_result.to_dict(),
                duration_ms=duration_ms,
            )

        except Exception as e:
            duration_ms = (time.perf_counter() - start_time) * 1000
            return ExecutionResult(
                case_id=test_case.id,
                case_title=test_case.title,
                status=ExecutionStatus.ERROR,
                expected_output=test_case.expected_output,
                duration_ms=duration_ms,
                error_message=str(e),
            )

    def execute_batch(
        self,
        test_cases: List[TestCase],
        adapter: AdapterBase,
        max_concurrency: int = 4
    ) -> ExecutionSummary:
        """
        Execute a batch of test cases against the adapter.

        Args:
            test_cases: List of TestCase objects to execute
            adapter: Adapter instance to use for execution
            max_concurrency: Maximum number of concurrent executions

        Returns:
            ExecutionSummary with statistics and detailed results
        """
        if not test_cases:
            return ExecutionSummary(
                total=0, passed=0, failed=0, errors=0, total_duration_ms=0.0
            )

        results: List[ExecutionResult] = []
        total_start = time.perf_counter()

        # Use ThreadPoolExecutor for concurrent execution
        with ThreadPoolExecutor(max_workers=max_concurrency) as executor:
            futures = [
                executor.submit(self._execute_single, case, adapter)
                for case in test_cases
            ]

            for i, future in enumerate(futures):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    # Handle future execution exception
                    results.append(ExecutionResult(
                        case_id=None,
                        case_title="Unknown",
                        status=ExecutionStatus.ERROR,
                        error_message=str(e),
                    ))

                # Progress callback every N cases
                if self.progress_callback and (i + 1) % max_concurrency == 0:
                    self.progress_callback(i + 1, len(test_cases))

        total_duration_ms = (time.perf_counter() - total_start) * 1000

        passed = sum(1 for r in results if r.status == ExecutionStatus.PASS)
        failed = sum(1 for r in results if r.status == ExecutionStatus.FAIL)
        errors = sum(1 for r in results if r.status == ExecutionStatus.ERROR)

        return ExecutionSummary(
            total=len(test_cases),
            passed=passed,
            failed=failed,
            errors=errors,
            total_duration_ms=total_duration_ms,
            results=results,
        )

    async def execute_batch_async(
        self,
        test_cases: List[TestCase],
        adapter: AdapterBase,
        max_concurrency: int = 4
    ) -> ExecutionSummary:
        """
        Async version of execute_batch using asyncio.

        Args:
            test_cases: List of TestCase objects to execute
            adapter: Adapter instance to use for execution
            max_concurrency: Maximum number of concurrent executions

        Returns:
            ExecutionSummary with statistics and detailed results
        """
        if not test_cases:
            return ExecutionSummary(
                total=0, passed=0, failed=0, errors=0, total_duration_ms=0.0
            )

        results: List[ExecutionResult] = []
        total_start = time.perf_counter()
        semaphore = asyncio.Semaphore(max_concurrency)

        async def execute_with_semaphore(case: TestCase) -> ExecutionResult:
            async with semaphore:
                return await asyncio.to_thread(self._execute_single, case, adapter)

        tasks = [execute_with_semaphore(case) for case in test_cases]

        for i, coro in enumerate(asyncio.as_completed(tasks)):
            try:
                result = await coro
                results.append(result)
            except Exception as e:
                results.append(ExecutionResult(
                    case_id=None,
                    case_title="Unknown",
                    status=ExecutionStatus.ERROR,
                    error_message=str(e),
                ))

            if self.progress_callback and (i + 1) % max_concurrency == 0:
                self.progress_callback(i + 1, len(test_cases))

        total_duration_ms = (time.perf_counter() - total_start) * 1000

        passed = sum(1 for r in results if r.status == ExecutionStatus.PASS)
        failed = sum(1 for r in results if r.status == ExecutionStatus.FAIL)
        errors = sum(1 for r in results if r.status == ExecutionStatus.ERROR)

        return ExecutionSummary(
            total=len(test_cases),
            passed=passed,
            failed=failed,
            errors=errors,
            total_duration_ms=total_duration_ms,
            results=results,
        )