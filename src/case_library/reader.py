"""
Case library reader module.
Supports reading test cases from JSON and YAML files.
"""

import json
import yaml
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class TestCase:
    """Represents a test case in HIS_OP_LOG format."""
    id: Optional[str] = None
    title: str = ""
    category: str = ""
    input_data: Dict[str, Any] = None
    expected_output: Dict[str, Any] = None
    tags: List[str] = None

    def __post_init__(self):
        if self.input_data is None:
            self.input_data = {}
        if self.expected_output is None:
            self.expected_output = {}
        if self.tags is None:
            self.tags = []


class CaseReadError(Exception):
    """Raised when case reading fails."""
    pass


class CaseFormatError(Exception):
    """Raised when case format is invalid."""
    pass


def read_json_file(file_path: str) -> List[Dict[str, Any]]:
    """
    Read and parse a JSON file containing test cases.

    Args:
        file_path: Path to the JSON file

    Returns:
        List of case dictionaries

    Raises:
        CaseReadError: If file cannot be read or parsed
    """
    try:
        path = Path(file_path)
        if not path.exists():
            raise CaseReadError(f"File not found: {file_path}")

        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        if isinstance(data, dict):
            # Single case wrapped in dict
            if 'cases' in data:
                return data['cases']
            return [data]
        elif isinstance(data, list):
            return data
        else:
            raise CaseFormatError(f"Unexpected data type in JSON: {type(data)}")

    except json.JSONDecodeError as e:
        raise CaseReadError(f"Invalid JSON format in {file_path}: {e}")
    except Exception as e:
        raise CaseReadError(f"Error reading JSON file {file_path}: {e}")


def read_yaml_file(file_path: str) -> List[Dict[str, Any]]:
    """
    Read and parse a YAML file containing test cases.

    Args:
        file_path: Path to the YAML file

    Returns:
        List of case dictionaries

    Raises:
        CaseReadError: If file cannot be read or parsed
    """
    try:
        path = Path(file_path)
        if not path.exists():
            raise CaseReadError(f"File not found: {file_path}")

        with open(path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)

        if data is None:
            return []

        if isinstance(data, dict):
            if 'cases' in data:
                return data['cases']
            return [data]
        elif isinstance(data, list):
            return data
        else:
            raise CaseFormatError(f"Unexpected data type in YAML: {type(data)}")

    except yaml.YAMLError as e:
        raise CaseReadError(f"Invalid YAML format in {file_path}: {e}")
    except Exception as e:
        raise CaseReadError(f"Error reading YAML file {file_path}: {e}")


def parse_case_from_dict(data: Dict[str, Any]) -> TestCase:
    """
    Parse a test case from a dictionary.

    Args:
        data: Dictionary containing case data

    Returns:
        TestCase object

    Raises:
        CaseFormatError: If required fields are missing
    """
    required_input_fields = ['patient_id', 'age', 'weight', 'pregnancy', 'medication', 'dosage', 'route']

    input_data = data.get('input_data', {})
    if not isinstance(input_data, dict):
        raise CaseFormatError(f"input_data must be a dictionary")

    # Check for required HIS_OP_LOG fields
    missing_fields = [f for f in required_input_fields if f not in input_data]
    if missing_fields:
        raise CaseFormatError(f"Missing required HIS_OP_LOG fields: {', '.join(missing_fields)}")

    return TestCase(
        id=data.get('id'),
        title=data.get('title', ''),
        category=data.get('category', ''),
        input_data=input_data,
        expected_output=data.get('expected_output', {}),
        tags=data.get('tags', [])
    )


def read_cases_from_file(file_path: str, format: Optional[str] = None) -> List[TestCase]:
    """
    Read test cases from a JSON or YAML file.

    Args:
        file_path: Path to the case file
        format: File format ('json' or 'yaml'), auto-detected if None

    Returns:
        List of TestCase objects

    Raises:
        CaseReadError: If file cannot be read
        CaseFormatError: If case format is invalid
    """
    path = Path(file_path)
    if not path.exists():
        raise CaseReadError(f"File not found: {file_path}")

    # Auto-detect format from extension
    if format is None:
        ext = path.suffix.lower()
        if ext in ['.json', '.jsonl']:
            format = 'json'
        elif ext in ['.yaml', '.yml']:
            format = 'yaml'
        else:
            raise CaseFormatError(f"Cannot auto-detect format from extension: {ext}")

    # Read raw data
    if format == 'json':
        raw_cases = read_json_file(file_path)
    elif format == 'yaml':
        raw_cases = read_yaml_file(file_path)
    else:
        raise CaseFormatError(f"Unsupported format: {format}")

    # Parse into TestCase objects
    cases = []
    errors = []

    for i, raw in enumerate(raw_cases):
        try:
            case = parse_case_from_dict(raw)
            cases.append(case)
        except CaseFormatError as e:
            errors.append(f"Case {i+1}: {e}")

    if errors:
        # Log errors but don't fail entirely
        # Return what we can parse
        pass

    return cases


def validate_case(case: TestCase) -> List[str]:
    """
    Validate a test case and return list of issues.

    Args:
        case: TestCase to validate

    Returns:
        List of validation issue descriptions (empty if valid)
    """
    issues = []

    # Check required input fields
    required = ['patient_id', 'age', 'weight', 'pregnancy', 'medication', 'dosage', 'route']
    for field in required:
        if field not in case.input_data:
            issues.append(f"Missing required field in input_data: {field}")

    # Validate data types
    if 'age' in case.input_data:
        age = case.input_data['age']
        if not isinstance(age, (int, float)) or age < 0 or age > 150:
            issues.append(f"Invalid age value: {age}")

    if 'weight' in case.input_data:
        weight = case.input_data['weight']
        if not isinstance(weight, (int, float)) or weight <= 0:
            issues.append(f"Invalid weight value: {weight}")

    if 'pregnancy' in case.input_data:
        pregnancy = case.input_data['pregnancy']
        if not isinstance(pregnancy, bool):
            issues.append(f"Invalid pregnancy value: must be boolean, got {type(pregnancy)}")

    return issues