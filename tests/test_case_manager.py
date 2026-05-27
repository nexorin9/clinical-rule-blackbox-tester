"""
Unit tests for case library manager module.
"""

import json
import tempfile
import pytest
from pathlib import Path
from src.case_library.manager import (
    CaseManager,
    CaseManagerError,
    CaseModel
)
from src.case_library.reader import TestCase


@pytest.fixture
def case_manager():
    """Create an in-memory case manager for testing."""
    return CaseManager(db_path=":memory:")


@pytest.fixture
def sample_case():
    """Create a sample test case."""
    return TestCase(
        id='test-001',
        title='Children Dosage Test',
        category='dosage',
        input_data={
            'patient_id': 'P001',
            'age': 6,
            'weight': 20,
            'pregnancy': False,
            'medication': 'Amoxicillin',
            'dosage': 300,
            'route': 'oral'
        },
        expected_output={'warning_level': 'warning'},
        tags=['pediatric', 'dosage']
    )


class TestCaseManagerAddGet:
    """Tests for add_case and get_case methods."""

    def test_add_case(self, case_manager, sample_case):
        """Test adding a case."""
        model = case_manager.add_case(sample_case)
        assert model.id == 'test-001'
        assert model.title == 'Children Dosage Test'
        assert model.category == 'dosage'

    def test_add_case_generates_id_if_missing(self, case_manager):
        """Test that ID is generated if not provided."""
        case = TestCase(
            title='No ID Case',
            category='test',
            input_data={
                'patient_id': 'P001', 'age': 10, 'weight': 30,
                'pregnancy': False, 'medication': 'Drug', 'dosage': 100, 'route': 'oral'
            }
        )
        model = case_manager.add_case(case)
        assert model.id is not None
        assert model.id.startswith('case-')

    def test_get_case(self, case_manager, sample_case):
        """Test getting a case by ID."""
        case_manager.add_case(sample_case)
        retrieved = case_manager.get_case('test-001')
        assert retrieved is not None
        assert retrieved.id == 'test-001'
        assert retrieved.title == 'Children Dosage Test'

    def test_get_case_not_found(self, case_manager):
        """Test getting a nonexistent case returns None."""
        result = case_manager.get_case('nonexistent-id')
        assert result is None


class TestCaseManagerList:
    """Tests for list_cases method."""

    def test_list_cases_empty(self, case_manager):
        """Test listing cases when library is empty."""
        result = case_manager.list_cases()
        assert result['items'] == []
        assert result['total'] == 0

    def test_list_cases_with_cases(self, case_manager, sample_case):
        """Test listing cases with some cases."""
        case_manager.add_case(sample_case)
        result = case_manager.list_cases()
        assert len(result['items']) == 1
        assert result['total'] == 1

    def test_list_cases_filter_by_category(self, case_manager, sample_case):
        """Test filtering cases by category."""
        case_manager.add_case(sample_case)

        case2 = TestCase(
            id='test-002',
            title='Pregnancy Test',
            category='pregnancy',
            input_data={
                'patient_id': 'P002', 'age': 25, 'weight': 60,
                'pregnancy': True, 'medication': 'Drug', 'dosage': 100, 'route': 'oral'
            }
        )
        case_manager.add_case(case2)

        result = case_manager.list_cases(category='dosage')
        assert len(result['items']) == 1
        assert result['items'][0].category == 'dosage'

    def test_list_cases_filter_by_tags(self, case_manager, sample_case):
        """Test filtering cases by tags."""
        case_manager.add_case(sample_case)

        case2 = TestCase(
            id='test-002',
            title='Other Test',
            category='test',
            input_data={
                'patient_id': 'P002', 'age': 25, 'weight': 60,
                'pregnancy': False, 'medication': 'Drug', 'dosage': 100, 'route': 'oral'
            },
            tags=['other']
        )
        case_manager.add_case(case2)

        result = case_manager.list_cases(tags=['pediatric'])
        assert len(result['items']) == 1
        assert 'pediatric' in result['items'][0].tags

    def test_list_cases_pagination(self, case_manager):
        """Test pagination of case listing."""
        for i in range(15):
            case = TestCase(
                id=f'test-{i:03d}',
                title=f'Test Case {i}',
                category='test',
                input_data={
                    'patient_id': f'P{i:03d}', 'age': 10, 'weight': 30,
                    'pregnancy': False, 'medication': 'Drug', 'dosage': 100, 'route': 'oral'
                }
            )
            case_manager.add_case(case)

        result = case_manager.list_cases(page=1, page_size=10)
        assert len(result['items']) == 10
        assert result['total'] == 15
        assert result['total_pages'] == 2

        result2 = case_manager.list_cases(page=2, page_size=10)
        assert len(result2['items']) == 5


class TestCaseManagerUpdateDelete:
    """Tests for update_case and delete_case methods."""

    def test_update_case(self, case_manager, sample_case):
        """Test updating a case."""
        case_manager.add_case(sample_case)

        updated_case = TestCase(
            id='test-001',
            title='Updated Title',
            category='dosage',
            input_data={
                'patient_id': 'P001', 'age': 7, 'weight': 22,
                'pregnancy': False, 'medication': 'Amoxicillin',
                'dosage': 350, 'route': 'oral'
            }
        )
        result = case_manager.update_case('test-001', updated_case)

        assert result is not None
        assert result.title == 'Updated Title'

    def test_update_case_not_found(self, case_manager, sample_case):
        """Test updating a nonexistent case returns None."""
        result = case_manager.update_case('nonexistent-id', sample_case)
        assert result is None

    def test_delete_case(self, case_manager, sample_case):
        """Test deleting a case."""
        case_manager.add_case(sample_case)
        result = case_manager.delete_case('test-001')
        assert result is True

        # Verify deletion
        retrieved = case_manager.get_case('test-001')
        assert retrieved is None

    def test_delete_case_not_found(self, case_manager):
        """Test deleting a nonexistent case returns False."""
        result = case_manager.delete_case('nonexistent-id')
        assert result is False


class TestCaseManagerExport:
    """Tests for export methods."""

    def test_export_to_json(self, case_manager, sample_case):
        """Test exporting cases to JSON."""
        case_manager.add_case(sample_case)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            path = f.name

        try:
            count = case_manager.export_to_json(path)
            assert count == 1

            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            assert 'cases' in data
            assert len(data['cases']) == 1
            assert data['cases'][0]['id'] == 'test-001'
        finally:
            Path(path).unlink(missing_ok=True)

    def test_export_to_yaml(self, case_manager, sample_case):
        """Test exporting cases to YAML."""
        case_manager.add_case(sample_case)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            path = f.name

        try:
            count = case_manager.export_to_yaml(path)
            assert count == 1
        finally:
            Path(path).unlink(missing_ok=True)


class TestCaseManagerStatistics:
    """Tests for get_statistics method."""

    def test_get_statistics_empty(self, case_manager):
        """Test statistics on empty library."""
        stats = case_manager.get_statistics()
        assert stats['total_cases'] == 0
        assert stats['by_category'] == {}

    def test_get_statistics_with_cases(self, case_manager, sample_case):
        """Test statistics with cases."""
        case_manager.add_case(sample_case)

        case2 = TestCase(
            id='test-002',
            title='Pregnancy Test',
            category='pregnancy',
            input_data={
                'patient_id': 'P002', 'age': 25, 'weight': 60,
                'pregnancy': True, 'medication': 'Drug', 'dosage': 100, 'route': 'oral'
            },
            tags=['pregnancy']
        )
        case_manager.add_case(case2)

        stats = case_manager.get_statistics()
        assert stats['total_cases'] == 2
        assert 'dosage' in stats['by_category']
        assert 'pregnancy' in stats['by_category']
        assert stats['by_category']['dosage'] == 1
        assert stats['by_category']['pregnancy'] == 1