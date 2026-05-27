"""
Case library manager with SQLite persistence.
Provides CRUD operations for test cases.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

import yaml
import sqlalchemy
from sqlalchemy import create_engine, Column, String, Text, DateTime, JSON, func
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError

from .reader import TestCase, CaseFormatError

Base = declarative_base()


class CaseModel(Base):
    """SQLAlchemy model for test cases."""
    __tablename__ = 'cases'

    id = Column(String(50), primary_key=True)
    title = Column(String(200), nullable=False)
    category = Column(String(100), nullable=False, default='')
    input_data = Column(JSON, nullable=False)
    expected_output = Column(JSON, nullable=False, default=dict)
    tags = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_test_case(self) -> TestCase:
        """Convert to TestCase dataclass."""
        return TestCase(
            id=self.id,
            title=self.title,
            category=self.category,
            input_data=self.input_data,
            expected_output=self.expected_output,
            tags=self.tags or []
        )

    @staticmethod
    def from_test_case(case: TestCase) -> 'CaseModel':
        """Create CaseModel from TestCase."""
        return CaseModel(
            id=case.id or '',
            title=case.title,
            category=case.category,
            input_data=case.input_data,
            expected_output=case.expected_output,
            tags=case.tags
        )


class CaseManagerError(Exception):
    """Raised when case manager operation fails."""
    pass


class CaseManager:
    """
    Case library manager with SQLite persistence.
    Provides CRUD operations and querying capabilities.
    """

    def __init__(self, db_path: str = ":memory:"):
        """
        Initialize case manager.

        Args:
            db_path: Path to SQLite database file, or ":memory:" for in-memory
        """
        self.db_path = db_path
        self.engine = create_engine(
            f"sqlite:///{db_path}" if db_path != ":memory:" else "sqlite:///:memory:",
            echo=False
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

    def _get_session(self) -> Session:
        """Get a new database session."""
        return self.Session()

    def add_case(self, case: TestCase) -> CaseModel:
        """
        Add a new test case to the library.

        Args:
            case: TestCase to add

        Returns:
            The created CaseModel

        Raises:
            CaseManagerError: If case cannot be added
        """
        if not case.id:
            case.id = f"case-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}"

        session = self._get_session()
        try:
            model = CaseModel.from_test_case(case)
            session.add(model)
            session.commit()
            session.refresh(model)
            return model
        except SQLAlchemyError as e:
            session.rollback()
            raise CaseManagerError(f"Failed to add case: {e}")
        finally:
            session.close()

    def get_case(self, case_id: str) -> Optional[TestCase]:
        """
        Get a case by ID.

        Args:
            case_id: ID of the case

        Returns:
            TestCase if found, None otherwise
        """
        session = self._get_session()
        try:
            model = session.query(CaseModel).filter_by(id=case_id).first()
            if model:
                return model.to_test_case()
            return None
        finally:
            session.close()

    def list_cases(
        self,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        page: int = 1,
        page_size: int = 20,
        order_by: str = 'created_at',
        order_desc: bool = True
    ) -> Dict[str, Any]:
        """
        List cases with optional filtering and pagination.

        Args:
            category: Filter by category
            tags: Filter by tags (any match)
            page: Page number (1-indexed)
            page_size: Number of items per page
            order_by: Field to order by
            order_desc: True for descending order

        Returns:
            Dict with 'items', 'total', 'page', 'page_size', 'total_pages'
        """
        session = self._get_session()
        try:
            query = session.query(CaseModel)

            if category:
                query = query.filter_by(category=category)

            if tags:
                for tag in tags:
                    query = query.filter(CaseModel.tags.contains(tag))

            # Get total count before pagination
            total = query.count()

            # Apply ordering
            order_col = getattr(CaseModel, order_by, CaseModel.created_at)
            if order_desc:
                query = query.order_by(order_col.desc())
            else:
                query = query.order_by(order_col.asc())

            # Apply pagination
            offset = (page - 1) * page_size
            models = query.offset(offset).limit(page_size).all()

            return {
                'items': [m.to_test_case() for m in models],
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size if total > 0 else 0
            }
        finally:
            session.close()

    def update_case(self, case_id: str, case: TestCase) -> Optional[TestCase]:
        """
        Update an existing case.

        Args:
            case_id: ID of case to update
            case: New case data

        Returns:
            Updated TestCase if found, None if not found
        """
        session = self._get_session()
        try:
            model = session.query(CaseModel).filter_by(id=case_id).first()
            if not model:
                return None

            model.title = case.title
            model.category = case.category
            model.input_data = case.input_data
            model.expected_output = case.expected_output
            model.tags = case.tags
            model.updated_at = datetime.utcnow()

            session.commit()
            session.refresh(model)
            return model.to_test_case()
        except SQLAlchemyError as e:
            session.rollback()
            raise CaseManagerError(f"Failed to update case: {e}")
        finally:
            session.close()

    def delete_case(self, case_id: str) -> bool:
        """
        Delete a case by ID.

        Args:
            case_id: ID of case to delete

        Returns:
            True if deleted, False if not found
        """
        session = self._get_session()
        try:
            model = session.query(CaseModel).filter_by(id=case_id).first()
            if not model:
                return False

            session.delete(model)
            session.commit()
            return True
        except SQLAlchemyError as e:
            session.rollback()
            raise CaseManagerError(f"Failed to delete case: {e}")
        finally:
            session.close()

    def export_to_json(self, file_path: str, case_ids: Optional[List[str]] = None) -> int:
        """
        Export cases to JSON file.

        Args:
            file_path: Output file path
            case_ids: Optional list of specific IDs to export, None for all

        Returns:
            Number of cases exported
        """
        session = self._get_session()
        try:
            query = session.query(CaseModel)
            if case_ids:
                query = query.filter(CaseModel.id.in_(case_ids))

            models = query.all()
            cases_data = [
                {
                    'id': m.id,
                    'title': m.title,
                    'category': m.category,
                    'input_data': m.input_data,
                    'expected_output': m.expected_output,
                    'tags': m.tags
                }
                for m in models
            ]

            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump({'cases': cases_data}, f, ensure_ascii=False, indent=2)

            return len(cases_data)
        finally:
            session.close()

    def export_to_yaml(self, file_path: str, case_ids: Optional[List[str]] = None) -> int:
        """
        Export cases to YAML file.

        Args:
            file_path: Output file path
            case_ids: Optional list of specific IDs to export, None for all

        Returns:
            Number of cases exported
        """
        session = self._get_session()
        try:
            query = session.query(CaseModel)
            if case_ids:
                query = query.filter(CaseModel.id.in_(case_ids))

            models = query.all()
            cases_data = [
                {
                    'id': m.id,
                    'title': m.title,
                    'category': m.category,
                    'input_data': m.input_data,
                    'expected_output': m.expected_output,
                    'tags': m.tags
                }
                for m in models
            ]

            with open(file_path, 'w', encoding='utf-8') as f:
                yaml.dump({'cases': cases_data}, f, allow_unicode=True, default_flow_style=False)

            return len(cases_data)
        finally:
            session.close()

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about the case library.

        Returns:
            Dict with counts by category, tags, etc.
        """
        session = self._get_session()
        try:
            total = session.query(CaseModel).count()

            # Count by category
            categories = session.query(
                CaseModel.category,
                func.count(CaseModel.id)
            ).group_by(CaseModel.category).all()

            category_counts = {cat: count for cat, count in categories}

            # Most common tags
            all_models = session.query(CaseModel.tags).all()
            tag_counts: Dict[str, int] = {}
            for model in all_models:
                for tag in (model.tags or []):
                    tag_counts[tag] = tag_counts.get(tag, 0) + 1

            top_tags = sorted(tag_counts.items(), key=lambda x: -x[1])[:10]

            return {
                'total_cases': total,
                'by_category': category_counts,
                'top_tags': top_tags
            }
        finally:
            session.close()


# Global instance for use across the application
_default_db_path = Path("data/case_library.db")
_default_db_path.parent.mkdir(parents=True, exist_ok=True)

default_manager: Optional[CaseManager] = None


def get_default_manager() -> CaseManager:
    """Get or create the default case manager instance."""
    global default_manager
    if default_manager is None:
        default_manager = CaseManager(db_path=str(_default_db_path))
    return default_manager