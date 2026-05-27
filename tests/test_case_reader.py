"""
Unit tests for case library reader module.
"""

import json
import tempfile
import pytest
from pathlib import Path
from src.case_library.reader import (
    TestCase,
    CaseReadError,
    CaseFormatError,
    read_json_file,
    read_yaml_file,
    parse_case_from_dict,
    read_cases_from_file,
    validate_case
)


class TestReadJsonFile:
    """Tests for JSON file reading."""

    def test_read_valid_json_array(self):
        """Test reading a valid JSON file with array of cases."""
        data = [
            {'id': '1', 'title': 'Test 1', 'input_data': {
                'patient_id': 'P001', 'age': 10, 'weight': 30,
                'pregnancy': False, 'medication': 'Amoxicillin',
                'dosage': 250, 'route': 'oral'
            }},
            {'id': '2', 'title': 'Test 2', 'input_data': {
                'patient_id': 'P002', 'age': 25, 'weight': 60,
                'pregnancy': True, 'medication': ' isotretinoin',
                'dosage': 20, 'route': 'oral'
            }}
        ]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({'cases': data}, f)
            f.flush()
            cases = read_json_file(f.name)
            assert len(cases) == 2
            assert cases[0]['id'] == '1'

    def test_read_single_case_json(self):
        """Test reading a JSON file with single case wrapped in dict."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump({
                'id': '1',
                'title': 'Single Case',
                'input_data': {
                    'patient_id': 'P001', 'age': 10, 'weight': 30,
                    'pregnancy': False, 'medication': 'Amoxicillin',
                    'dosage': 250, 'route': 'oral'
                }
            }, f)
            f.flush()
            cases = read_json_file(f.name)
            assert len(cases) == 1

    def test_read_nonexistent_file_raises_error(self):
        """Test that reading nonexistent file raises CaseReadError."""
        with pytest.raises(CaseReadError, match="File not found"):
            read_json_file('/nonexistent/path/cases.json')

    def test_read_invalid_json_raises_error(self):
        """Test that invalid JSON raises CaseReadError."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ invalid json }")
            f.flush()
            with pytest.raises(CaseReadError, match="Invalid JSON format"):
                read_json_file(f.name)


class TestReadYamlFile:
    """Tests for YAML file reading."""

    def test_read_valid_yaml(self):
        """Test reading a valid YAML file."""
        yaml_content = """
cases:
  - id: '1'
    title: YAML Test Case
    input_data:
      patient_id: P001
      age: 8
      weight: 25
      pregnancy: false
      medication: Penicillin
      dosage: 200
      route: oral
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            cases = read_yaml_file(f.name)
            assert len(cases) == 1
            assert cases[0]['id'] == '1'

    def test_read_empty_yaml_returns_empty_list(self):
        """Test that empty YAML returns empty list."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write("")
            f.flush()
            cases = read_yaml_file(f.name)
            assert cases == []


class TestParseCaseFromDict:
    """Tests for case parsing from dictionary."""

    def test_parse_valid_case(self):
        """Test parsing a valid case dictionary."""
        data = {
            'id': 'case-001',
            'title': 'Children Dosage Test',
            'category': 'dosage',
            'input_data': {
                'patient_id': 'P001',
                'age': 6,
                'weight': 20,
                'pregnancy': False,
                'medication': 'Amoxicillin',
                'dosage': 300,
                'route': 'oral'
            },
            'expected_output': {
                'warning_level': 'warning'
            },
            'tags': ['pediatric', 'dosage']
        }
        case = parse_case_from_dict(data)
        assert case.id == 'case-001'
        assert case.title == 'Children Dosage Test'
        assert case.category == 'dosage'
        assert case.input_data['age'] == 6
        assert case.tags == ['pediatric', 'dosage']

    def test_parse_missing_required_fields_raises_error(self):
        """Test that missing required fields raise CaseFormatError."""
        data = {
            'id': 'bad-case',
            'title': 'Missing Fields',
            'input_data': {
                'patient_id': 'P001',
                'age': 6
                # Missing: weight, pregnancy, medication, dosage, route
            }
        }
        with pytest.raises(CaseFormatError, match="Missing required HIS_OP_LOG fields"):
            parse_case_from_dict(data)

    def test_parse_invalid_input_data_type_raises_error(self):
        """Test that non-dict input_data raises CaseFormatError."""
        data = {
            'title': 'Bad Input',
            'input_data': "not a dict"
        }
        with pytest.raises(CaseFormatError, match="input_data must be a dictionary"):
            parse_case_from_dict(data)


class TestValidateCase:
    """Tests for case validation."""

    def test_validate_valid_case_returns_empty(self):
        """Test that valid case has no issues."""
        case = TestCase(
            id='1',
            title='Valid Case',
            input_data={
                'patient_id': 'P001',
                'age': 10,
                'weight': 30,
                'pregnancy': False,
                'medication': 'Amoxicillin',
                'dosage': 250,
                'route': 'oral'
            }
        )
        issues = validate_case(case)
        assert issues == []

    def test_validate_missing_fields(self):
        """Test validation catches missing fields."""
        case = TestCase(
            id='1',
            title='Incomplete Case',
            input_data={
                'patient_id': 'P001'
                # Missing all other required fields
            }
        )
        issues = validate_case(case)
        assert len(issues) > 0
        assert any('weight' in issue for issue in issues)

    def test_validate_invalid_age(self):
        """Test validation catches invalid age values."""
        case = TestCase(
            id='1',
            title='Bad Age',
            input_data={
                'patient_id': 'P001',
                'age': -5,  # Invalid negative
                'weight': 30,
                'pregnancy': False,
                'medication': 'Amoxicillin',
                'dosage': 250,
                'route': 'oral'
            }
        )
        issues = validate_case(case)
        assert any('age' in issue for issue in issues)

    def test_validate_invalid_weight(self):
        """Test validation catches invalid weight values."""
        case = TestCase(
            id='1',
            title='Bad Weight',
            input_data={
                'patient_id': 'P001',
                'age': 10,
                'weight': -10,  # Invalid negative
                'pregnancy': False,
                'medication': 'Amoxicillin',
                'dosage': 250,
                'route': 'oral'
            }
        )
        issues = validate_case(case)
        assert any('weight' in issue for issue in issues)

    def test_validate_invalid_pregnancy_type(self):
        """Test validation catches non-boolean pregnancy value."""
        case = TestCase(
            id='1',
            title='Bad Pregnancy',
            input_data={
                'patient_id': 'P001',
                'age': 10,
                'weight': 30,
                'pregnancy': 'yes',  # Should be boolean
                'medication': 'Amoxicillin',
                'dosage': 250,
                'route': 'oral'
            }
        )
        issues = validate_case(case)
        assert any('pregnancy' in issue for issue in issues)


class TestReadCasesFromFile:
    """Tests for read_cases_from_file function."""

    def test_auto_detect_json_format(self):
        """Test auto-detection of JSON format."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump([{
                'id': '1',
                'title': 'Auto JSON',
                'input_data': {
                    'patient_id': 'P001', 'age': 10, 'weight': 30,
                    'pregnancy': False, 'medication': 'Amoxicillin',
                    'dosage': 250, 'route': 'oral'
                }
            }], f)
            f.flush()
            cases = read_cases_from_file(f.name)
            assert len(cases) == 1
            assert cases[0].title == 'Auto JSON'

    def test_explicit_json_format(self):
        """Test explicit JSON format specification."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            json.dump([{
                'id': '1',
                'title': 'Explicit JSON',
                'input_data': {
                    'patient_id': 'P001', 'age': 10, 'weight': 30,
                    'pregnancy': False, 'medication': 'Amoxicillin',
                    'dosage': 250, 'route': 'oral'
                }
            }], f)
            f.flush()
            cases = read_cases_from_file(f.name, format='json')
            assert len(cases) == 1

    def test_yaml_format_explicit(self):
        """Test explicit YAML format specification."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("""
- id: '1'
  title: Explicit YAML
  input_data:
    patient_id: P001
    age: 8
    weight: 25
    pregnancy: false
    medication: Penicillin
    dosage: 200
    route: oral
""")
            f.flush()
            cases = read_cases_from_file(f.name, format='yaml')
            assert len(cases) == 1
            assert cases[0].title == 'Explicit YAML'

    def test_unsupported_format_raises_error(self):
        """Test that unsupported format raises error."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as f:
            f.write("some content")
            f.flush()
            with pytest.raises(CaseFormatError, match="Cannot auto-detect format"):
                read_cases_from_file(f.name)

    def test_nonexistent_file_raises_error(self):
        """Test that nonexistent file raises CaseReadError."""
        with pytest.raises(CaseReadError, match="File not found"):
            read_cases_from_file('/nonexistent/cases.json')