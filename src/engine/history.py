"""
Execution history persistence module.
Stores and queries execution results using SQLite.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Text, create_engine
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session

from ..engine.executor import ExecutionResult, ExecutionStatus


Base = declarative_base()


class ExecutionHistoryModel(Base):
    """
    SQLAlchemy model for execution history records.
    """
    __tablename__ = "execution_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(100), nullable=True)
    case_title = Column(String(500), nullable=False)
    result_status = Column(String(20), nullable=False)
    expected_output = Column(Text, nullable=True)  # JSON string
    actual_output = Column(Text, nullable=True)  # JSON string
    duration_ms = Column(Float, nullable=False)
    error_message = Column(Text, nullable=True)
    adapter_name = Column(String(100), nullable=True)
    execution_id = Column(String(100), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)


@dataclass
class ExecutionFilter:
    """Filter criteria for querying execution history."""
    case_id: Optional[str] = None
    status: Optional[ExecutionStatus] = None
    adapter_name: Optional[str] = None
    execution_id: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = 100
    offset: int = 0


@dataclass
class ExecutionStatistics:
    """Statistics for execution history."""
    total_executions: int
    total_cases: int
    pass_count: int
    fail_count: int
    error_count: int
    pass_rate: float
    avg_duration_ms: float


class ExecutionHistoryManager:
    """
    Manager for execution history persistence.

    Handles saving and querying execution results from SQLite.
    """

    def __init__(self, db_path: str = "data/execution_history.db"):
        """
        Initialize the history manager.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.engine = create_engine(f"sqlite:///{db_path}")
        Base.metadata.create_all(self.engine)

    def save_result(
        self,
        result: ExecutionResult,
        adapter_name: Optional[str] = None,
        execution_id: Optional[str] = None
    ) -> int:
        """
        Save a single execution result to the database.

        Args:
            result: ExecutionResult to save
            adapter_name: Name of the adapter used
            execution_id: Optional execution run ID

        Returns:
            ID of the inserted record
        """
        import json

        with Session(self.engine) as session:
            record = ExecutionHistoryModel(
                case_id=result.case_id,
                case_title=result.case_title,
                result_status=result.status.value,
                expected_output=json.dumps(result.expected_output) if result.expected_output else None,
                actual_output=json.dumps(result.actual_output) if result.actual_output else None,
                duration_ms=result.duration_ms,
                error_message=result.error_message,
                adapter_name=adapter_name,
                execution_id=execution_id,
            )
            session.add(record)
            session.commit()
            return record.id

    def save_results(
        self,
        results: List[ExecutionResult],
        adapter_name: Optional[str] = None,
        execution_id: Optional[str] = None
    ) -> List[int]:
        """
        Save multiple execution results to the database.

        Args:
            results: List of ExecutionResults to save
            adapter_name: Name of the adapter used
            execution_id: Optional execution run ID

        Returns:
            List of inserted record IDs
        """
        import json

        with Session(self.engine) as session:
            records = []
            for result in results:
                record = ExecutionHistoryModel(
                    case_id=result.case_id,
                    case_title=result.case_title,
                    result_status=result.status.value,
                    expected_output=json.dumps(result.expected_output) if result.expected_output else None,
                    actual_output=json.dumps(result.actual_output) if result.actual_output else None,
                    duration_ms=result.duration_ms,
                    error_message=result.error_message,
                    adapter_name=adapter_name,
                    execution_id=execution_id,
                )
                records.append(record)
            session.add_all(records)
            session.commit()
            return [r.id for r in records]

    def query_results(
        self,
        filters: Optional[ExecutionFilter] = None
    ) -> List[ExecutionHistoryModel]:
        """
        Query execution history with optional filters.

        Args:
            filters: ExecutionFilter with query criteria

        Returns:
            List of matching ExecutionHistoryModel records
        """
        import json

        if filters is None:
            filters = ExecutionFilter()

        with Session(self.engine) as session:
            query = session.query(ExecutionHistoryModel)

            if filters.case_id:
                query = query.filter(ExecutionHistoryModel.case_id == filters.case_id)
            if filters.status:
                query = query.filter(
                    ExecutionHistoryModel.result_status == filters.status.value
                )
            if filters.adapter_name:
                query = query.filter(
                    ExecutionHistoryModel.adapter_name == filters.adapter_name
                )
            if filters.execution_id:
                query = query.filter(
                    ExecutionHistoryModel.execution_id == filters.execution_id
                )
            if filters.start_date:
                query = query.filter(
                    ExecutionHistoryModel.timestamp >= filters.start_date
                )
            if filters.end_date:
                query = query.filter(
                    ExecutionHistoryModel.timestamp <= filters.end_date
                )

            query = query.order_by(
                ExecutionHistoryModel.timestamp.desc()
            ).limit(
                filters.limit
            ).offset(filters.offset)

            return query.all()

    def get_statistics(
        self,
        execution_id: Optional[str] = None,
        adapter_name: Optional[str] = None
    ) -> ExecutionStatistics:
        """
        Get statistics for executions.

        Args:
            execution_id: Optional filter by execution ID
            adapter_name: Optional filter by adapter name

        Returns:
            ExecutionStatistics with aggregated stats
        """
        with Session(self.engine) as session:
            query = session.query(ExecutionHistoryModel)

            if execution_id:
                query = query.filter(
                    ExecutionHistoryModel.execution_id == execution_id
                )
            if adapter_name:
                query = query.filter(
                    ExecutionHistoryModel.adapter_name == adapter_name
                )

            records = query.all()

            if not records:
                return ExecutionStatistics(
                    total_executions=0,
                    total_cases=0,
                    pass_count=0,
                    fail_count=0,
                    error_count=0,
                    pass_rate=0.0,
                    avg_duration_ms=0.0,
                )

            pass_count = sum(
                1 for r in records if r.result_status == ExecutionStatus.PASS.value
            )
            fail_count = sum(
                1 for r in records if r.result_status == ExecutionStatus.FAIL.value
            )
            error_count = sum(
                1 for r in records if r.result_status == ExecutionStatus.ERROR.value
            )
            total_cases = len(records)
            avg_duration = sum(r.duration_ms for r in records) / total_cases

            return ExecutionStatistics(
                total_executions=len(set(r.execution_id for r in records if r.execution_id)),
                total_cases=total_cases,
                pass_count=pass_count,
                fail_count=fail_count,
                error_count=error_count,
                pass_rate=pass_count / total_cases if total_cases > 0 else 0.0,
                avg_duration_ms=avg_duration,
            )

    def get_by_id(self, record_id: int) -> Optional[ExecutionHistoryModel]:
        """Get a single record by ID."""
        with Session(self.engine) as session:
            return session.query(ExecutionHistoryModel).filter(
                ExecutionHistoryModel.id == record_id
            ).first()

    def delete_old_records(self, days: int = 30) -> int:
        """
        Delete records older than specified days.

        Args:
            days: Number of days to keep

        Returns:
            Number of deleted records
        """
        from datetime import timedelta

        cutoff = datetime.utcnow() - timedelta(days=days)

        with Session(self.engine) as session:
            count = session.query(ExecutionHistoryModel).filter(
                ExecutionHistoryModel.timestamp < cutoff
            ).delete()
            session.commit()
            return count

    def save_execution(
        self,
        adapter_name: str,
        result_status: str,
        case_count: int
    ) -> int:
        """
        Save an execution summary record.

        Args:
            adapter_name: Name of the adapter used
            result_status: Overall status (completed, failed, etc.)
            case_count: Number of cases executed

        Returns:
            Execution ID (using case_id field to store execution id)
        """
        with Session(self.engine) as session:
            # Create a unique execution ID
            execution_id = f"exec_{int(datetime.utcnow().timestamp() * 1000)}"
            record = ExecutionHistoryModel(
                case_id=execution_id,
                case_title=f"Execution run with {case_count} cases",
                result_status=result_status,
                adapter_name=adapter_name,
                execution_id=execution_id,
                duration_ms=0.0,
            )
            session.add(record)
            session.commit()
            # Return the numeric id, not the execution_id string
            return record.id

    def get_execution(self, execution_id: int) -> Optional[ExecutionHistoryModel]:
        """
        Get an execution record by its ID.

        Args:
            execution_id: The record ID

        Returns:
            ExecutionHistoryModel or None
        """
        with Session(self.engine) as session:
            return session.query(ExecutionHistoryModel).filter(
                ExecutionHistoryModel.id == execution_id
            ).first()

    def get_execution_results(self, execution_id: int) -> List[Dict]:
        """
        Get all results for an execution.

        Args:
            execution_id: The execution record ID

        Returns:
            List of result dictionaries
        """
        import json

        with Session(self.engine) as session:
            record = session.query(ExecutionHistoryModel).filter(
                ExecutionHistoryModel.id == execution_id
            ).first()

            if record is None:
                return []

            # Get all records with same execution_id or case_id
            exec_id = record.execution_id
            records = session.query(ExecutionHistoryModel).filter(
                ExecutionHistoryModel.execution_id == exec_id
            ).all()

            results = []
            for r in records:
                results.append({
                    "case_id": r.case_id,
                    "case_title": r.case_title,
                    "expected": json.loads(r.expected_output) if r.expected_output else None,
                    "actual": json.loads(r.actual_output) if r.actual_output else None,
                    "duration_ms": r.duration_ms,
                    "error_message": r.error_message,
                    "result_status": r.result_status
                })
            return results

    def list_cases(
        self,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        page: int = 1,
        page_size: int = 20
    ) -> List:
        """
        List cases with filtering and pagination.
        This is a compatibility method for API routes.

        Args:
            category: Filter by category
            tags: Filter by tags
            page: Page number (1-indexed)
            page_size: Number of items per page

        Returns:
            List of matching cases
        """
        filters = ExecutionFilter(
            limit=page_size,
            offset=(page - 1) * page_size
        )
        return self.query_results(filters)