"""
FastAPI REST API routes for Clinical Rule Blackbox Tester.

Provides endpoints for case management, execution, and reporting.
"""

import time
from typing import Annotated, Optional
from datetime import datetime

from fastapi import FastAPI, Request, Response, status, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.case_library.manager import CaseManager
from src.case_library.reader import TestCase
from src.adapters.registry import AdapterRegistry
from src.adapters.base import AdapterBase, CDSSResult
from src.adapters.his_mock import HisMockAdapter
from src.engine.executor import BlackBoxExecutor
from src.engine.history import ExecutionHistoryManager
from src.engine.comparator import ResultComparator
from src.reporter.json_report import JsonReportGenerator
from src.reporter.html_report import HtmlReportGenerator


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Clinical Rule Blackbox Tester API",
        description="API for testing HIS/CDSS rule engine changes with blackbox regression testing",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Configure CORS - allow院内浏览器访问
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # In production, restrict to specific院内 domains
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start_time = time.time()
        request_id = f"{int(start_time * 1000)}"

        # Log request
        print(f"[{request_id}] {request.method} {request.url.path}")

        response = await call_next(request)

        # Log response time
        duration = time.time() - start_time
        print(f"[{request_id}] {request.method} {request.url.path} - {response.status_code} ({duration:.3f}s)")

        return response

    # Health check endpoint
    @app.get("/health", tags=["health"])
    async def health_check():
        """
        Health check endpoint.

        Returns service status for load balancer and monitoring.
        """
        return {"status": "ok"}

    @app.get("/api/v1/health", tags=["health"])
    async def health_check_v1():
        """
        Health check endpoint with API v1 prefix.

        Returns service status for load balancer and monitoring.
        """
        return {"status": "ok"}

    @app.get("/api/v1/ready", tags=["health"])
    async def readiness_check():
        """
        Readiness check endpoint.

        Checks if dependencies (database, adapters) are ready.
        For now, returns ok - extend with real checks.
        """
        # TODO: Check database connection
        # TODO: Check adapter loading
        return {
            "status": "ready",
            "database": "ok",
            "adapter": "ok"
        }

    @app.get("/api/v1/metrics", tags=["health"])
    async def metrics():
        """
        Basic metrics endpoint.

        Returns basic service metrics.
        """
        return {
            "status": "ok",
            "version": "1.0.0"
        }

    # Use file-based SQLite for case library persistence
    import pathlib
    _db_path = pathlib.Path("data/case_library.db")
    _db_path.parent.mkdir(parents=True, exist_ok=True)

    def get_case_manager() -> CaseManager:
        """Get CaseManager from app state, initializing if needed."""
        if not hasattr(app.state, 'case_manager') or app.state.case_manager is None:
            app.state.case_manager = CaseManager(db_path=str(_db_path))
        return app.state.case_manager

    def get_history_manager() -> ExecutionHistoryManager:
        """Get ExecutionHistoryManager from app state, initializing if needed."""
        if not hasattr(app.state, 'history_manager') or app.state.history_manager is None:
            app.state.history_manager = ExecutionHistoryManager()
        return app.state.history_manager

    def get_adapter_registry() -> AdapterRegistry:
        """Get AdapterRegistry from app state, initializing if needed."""
        if not hasattr(app.state, 'adapter_registry') or app.state.adapter_registry is None:
            app.state.adapter_registry = AdapterRegistry()
            app.state.adapter_registry.register("his_mock", HisMockAdapter)
            app.state.adapter_registry.set_default("his_mock")
        return app.state.adapter_registry

    # === Case Management Routes ===

    @app.post("/api/v1/cases/import", tags=["cases"], status_code=status.HTTP_201_CREATED)
    async def import_cases(request: Request):
        """
        Import cases from JSON or YAML data.

        Accepts either a single case object or an array of cases.
        """
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON in request body"
            )

        cases = data if isinstance(data, list) else [data]
        cm = get_case_manager()
        imported_count = 0
        errors = []

        for i, case_data in enumerate(cases):
            try:
                if "title" not in case_data:
                    errors.append({"index": i, "error": "Missing required field: title"})
                    continue

                # Parse input_data if needed (handle both dict and JSON string)
                input_data = case_data.get("input_data", {})
                expected_output = case_data.get("expected_output", {})

                # Create TestCase object
                case = TestCase(
                    title=case_data.get("title"),
                    category=case_data.get("category", "general"),
                    input_data=input_data,
                    expected_output=expected_output,
                    tags=case_data.get("tags", [])
                )

                cm.add_case(case)
                imported_count += 1
            except Exception as e:
                errors.append({"index": i, "error": str(e)})

        return {
            "imported": imported_count,
            "total": len(cases),
            "errors": errors if errors else None
        }

    @app.get("/api/v1/cases", tags=["cases"])
    async def list_cases(
        category: Optional[str] = Query(None, description="Filter by category"),
        tags: Optional[str] = Query(None, description="Filter by tags (comma-separated)"),
        page: int = Query(1, ge=1, description="Page number"),
        size: int = Query(20, ge=1, le=100, description="Page size")
    ):
        """
        List cases with optional filtering and pagination.
        """
        cm = get_case_manager()
        tag_list = [t.strip() for t in tags.split(",")] if tags else None

        result = cm.list_cases(
            category=category,
            tags=tag_list,
            page=page,
            page_size=size
        )

        return {
            "cases": [
                {
                    "id": c.id,
                    "title": c.title,
                    "category": c.category,
                    "tags": c.tags
                }
                for c in result['items']
            ],
            "page": page,
            "page_size": size,
            "total": result.get('total', 0)
        }

    @app.get("/api/v1/cases/{case_id}", tags=["cases"])
    async def get_case(case_id: str):
        """
        Get a single case by ID.
        """
        cm = get_case_manager()
        case = cm.get_case(case_id)
        if case is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Case with id {case_id} not found"
            )

        return {
            "id": case.id,
            "title": case.title,
            "category": case.category,
            "input_data": case.input_data,
            "expected_output": case.expected_output,
            "tags": case.tags
        }

    # === Execution Routes ===

    @app.post("/api/v1/execute", tags=["executions"], status_code=status.HTTP_201_CREATED)
    async def execute_cases(request: Request):
        """
        Execute cases and return results.

        Accepts a list of case IDs to execute.
        """
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid JSON in request body"
            )

        case_ids = data.get("case_ids", [])
        adapter_name = data.get("adapter", "his_mock")

        if not case_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="case_ids is required"
            )

        cm = get_case_manager()
        hm = get_history_manager()
        registry = get_adapter_registry()

        adapter = registry.get_adapter(adapter_name)
        if adapter is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Adapter '{adapter_name}' not found"
            )

        cases = []
        for cid in case_ids:
            case = cm.get_case(cid)
            if case:
                cases.append(case)

        if not cases:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No valid cases found"
            )

        executor = BlackBoxExecutor()
        execution_summary = executor.execute_batch(cases, adapter, max_concurrency=4)

        # Save execution history
        execution_id = hm.save_execution(
            adapter_name=adapter_name,
            result_status="completed",
            case_count=len(cases)
        )

        # Compare results
        comparator = ResultComparator()
        comparison_results = []
        passed = 0
        failed = 0
        errors = 0

        for result in execution_summary.results:
            # Find the corresponding case
            case = None
            for c in cases:
                if c.id == result.case_id:
                    case = c
                    break
            if case is None:
                case = TestCase(id=result.case_id, title=result.case_title)

            # Convert expected dict to CDSSResult for comparison
            expected = CDSSResult.from_dict(case.expected_output) if isinstance(case.expected_output, dict) else case.expected_output
            # Convert actual output dict back to CDSSResult for comparison
            actual = CDSSResult.from_dict(result.actual_output) if isinstance(result.actual_output, dict) else result.actual_output

            comparison = comparator.compare(expected, actual)
            comparison_results.append({
                "case_id": result.case_id,
                "case_title": result.case_title,
                "expected": expected,
                "actual": actual,
                "comparison": comparison.to_dict()
            })

            if comparison.is_match:
                passed += 1
            elif comparison.warning_level_match == False:
                failed += 1
            else:
                errors += 1

        return {
            "execution_id": execution_id,
            "summary": {
                "total": len(cases),
                "passed": passed,
                "failed": failed,
                "errors": errors
            },
            "results": comparison_results
        }

    @app.get("/api/v1/executions", tags=["executions"])
    async def list_executions(
        page: int = Query(1, ge=1, description="Page number"),
        size: int = Query(20, ge=1, le=100, description="Page size")
    ):
        """
        List execution history with pagination.
        """
        from src.engine.history import ExecutionFilter
        hm = get_history_manager()
        filters = ExecutionFilter(limit=size, offset=(page - 1) * size)
        executions = hm.query_results(filters)

        return {
            "executions": [
                {
                    "id": e.id,
                    "adapter_name": e.adapter_name,
                    "result_status": e.result_status,
                    "case_count": 1,
                    "execution_time": e.duration_ms,
                    "timestamp": e.timestamp.isoformat() if e.timestamp else None
                }
                for e in executions
            ],
            "page": page,
            "page_size": size
        }

    @app.get("/api/v1/executions/{execution_id}/report", tags=["executions"])
    async def get_execution_report(
        execution_id: int,
        format: str = Query("json", regex="^(json|html)$", description="Report format")
    ):
        """
        Get execution report in specified format.

        Supports JSON and HTML formats.
        """
        hm = get_history_manager()
        execution = hm.get_execution(execution_id)

        if execution is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Execution with id {execution_id} not found"
            )

        # Get all results for this execution
        results = hm.get_execution_results(execution_id)

        if format == "html":
            generator = HtmlReportGenerator()
            report = generator.generate(
                execution_summary={
                    "execution_id": execution_id,
                    "adapter_name": execution.adapter_name,
                    "case_count": execution.case_count,
                    "result_status": execution.result_status
                },
                comparison_results=results
            )
            return Response(content=report, media_type="text/html")
        else:
            generator = JsonReportGenerator()
            report = generator.generate(
                execution_summary={
                    "execution_id": execution_id,
                    "adapter_name": execution.adapter_name,
                    "case_count": execution.case_count,
                    "result_status": execution.result_status
                },
                comparison_results=results
            )
            return report

    return app


# Create app instance for uvicorn
app = create_app()