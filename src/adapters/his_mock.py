"""
Mock HIS/CDSS adapter for blackbox testing.
Simulates rule engine behavior using synthetic data.
"""

import time
from typing import Any, Dict, List, Optional

from .base import AdapterBase, CDSSResult, RuleMetadata


# Drug categories for interaction checking
PREGNANCY_CONTRAINDICATED_DRUGS = [
    "阿司匹林", "布洛芬", "华法林", "利巴韦林", "异维A酸",
    "甲氨蝶呤", "ACE抑制剂", "ARB类", "他汀类"
]

# Drug interactions: (drug_a, drug_b) -> (severity, message)
DRUG_INTERACTIONS = {
    ("抗菌药", "镇静剂"): ("warning", "抗菌药与镇静剂合用可能增强中枢抑制"),
    ("抗凝药", "NSAID"): ("warning", "抗凝药与NSAID合用增加出血风险"),
    ("降糖药", "β受体阻滞剂"): ("warning", "降糖药与β受体阻滞剂合用可能掩盖低血糖症状"),
    ("ACE抑制剂", "保钾利尿剂"): ("warning", "ACE抑制剂与保钾利尿剂合用可能引起高血钾"),
    ("大环内酯", "他汀类"): ("warning", "大环内酯与他汀类合用增加横纹肌溶解风险"),
}

# Max pediatric dosages (mg/kg/day) by medication category
PEDIATRIC_MAX_DOSAGE = {
    "阿莫西林": 50,    # mg/kg/day
    "头孢克洛": 40,
    "头孢克肟": 8,
    "布洛芬": 30,
    "对乙酰氨基酚": 15,
    "头孢曲松": 80,
}


def check_pediatric_dosage(age: int, weight: float, medication: str, dosage: float, route: str) -> Optional[CDSSResult]:
    """
    Check if pediatric dosage exceeds limits.

    Args:
        age: Patient age in years
        weight: Patient weight in kg
        medication: Medication name
        dosage: Given dosage in mg
        route: Administration route

    Returns:
        CDSSResult if rule triggered, None otherwise
    """
    if age >= 12:
        return None

    max_dosage_per_kg = PEDIATRIC_MAX_DOSAGE.get(medication)
    if max_dosage_per_kg is None:
        # Unknown medication, let it pass
        return None

    max_total_daily = max_dosage_per_kg * weight

    # For simplicity, assume single dose is compared against daily max
    # In real HIS, this would be cumulative daily dose
    if dosage > max_total_daily:
        return CDSSResult(
            warning_level="warning",
            message=f"儿童剂量超出上限：{medication} 日最大剂量 {max_total_daily:.1f}mg，您给了 {dosage}mg",
            rule_id="PED_002",
            contraindication_type="dosage_exceeded",
            triggered_rules=["PED_002"],
            metadata={"age": age, "weight": weight, "max_daily": max_total_daily}
        )

    # Special case for IV/IM route with certain drugs
    if route in ["静脉", "肌肉"] and medication == "头孢曲松" and dosage > 50 * weight:
        return CDSSResult(
            warning_level="warning",
            message="儿童静脉剂量需确认",
            rule_id="PED_004",
            contraindication_type="route_dosage_confirm",
            triggered_rules=["PED_004"],
            metadata={"age": age, "weight": weight, "route": route}
        )

    return None


def check_pregnancy_contraindication(pregnancy: bool, medication: str) -> Optional[CDSSResult]:
    """
    Check if medication is contraindicated in pregnancy.

    Args:
        pregnancy: True if patient is pregnant
        medication: Medication name

    Returns:
        CDSSResult if rule triggered, None otherwise
    """
    if not pregnancy:
        return None

    for contraindicated in PREGNANCY_CONTRAINDICATED_DRUGS:
        if contraindicated in medication or medication in contraindicated:
            return CDSSResult(
                warning_level="contraindication",
                message=f"孕期禁用药品：{medication} 在孕期禁用",
                rule_id="PREG_001",
                contraindication_type="pregnancy_contraindicated",
                triggered_rules=["PREG_001"],
                metadata={"medication": medication, "pregnancy": pregnancy}
            )

    return None


def check_drug_interactions(medication: str, other_medications: List[str]) -> Optional[CDSSResult]:
    """
    Check for drug interactions.

    Args:
        medication: Primary medication
        other_medications: List of other active medications

    Returns:
        CDSSResult if interaction found, None otherwise
    """
    for other in other_medications:
        # Check interaction categories
        for (cat_a, cat_b), (level, message) in DRUG_INTERACTIONS.items():
            if cat_a in medication or cat_a in other:
                if cat_b in medication or cat_b in other:
                    return CDSSResult(
                        warning_level=level,
                        message=message,
                        rule_id="DRUG_INTERACT_001",
                        contraindication_type="drug_interaction",
                        triggered_rules=["DRUG_INTERACT_001"],
                        metadata={"medication": medication, "interacting_drug": other}
                    )

    return None


class HisMockAdapter(AdapterBase):
    """
    Mock HIS/CDSS adapter for testing.

    Simulates rule engine behavior based on synthetic data patterns:
    - Pediatric dosage limits (age < 12)
    - Pregnancy contraindications
    - Drug interactions

    This adapter is used when no real HIS/CDSS is available,
    allowing blackbox testing with predictable, deterministic results.
    """

    def __init__(self, latency_ms: float = 0.0):
        """
        Initialize the mock adapter.

        Args:
            latency_ms: Simulated response latency in milliseconds
        """
        self.latency_ms = latency_ms
        self._rule_metadata = RuleMetadata(
            adapter_name="his_mock",
            adapter_version="1.0.0",
            rules_count=38,  # Based on seed cases count
            description="Mock HIS/CDSS adapter for blackbox testing",
            capabilities=[
                "pediatric_dosage_check",
                "pregnancy_contraindication_check",
                "drug_interaction_check",
                "cross_department_permission_check"
            ]
        )

    def execute(self, test_case: Any) -> CDSSResult:
        """
        Execute a test case against the mock CDSS rules.

        Args:
            test_case: TestCase object or dict with input_data

        Returns:
            CDSSResult from mock rule evaluation
        """
        if self.latency_ms > 0:
            time.sleep(self.latency_ms / 1000.0)

        # Extract input data
        if hasattr(test_case, 'input_data'):
            input_data = test_case.input_data
        elif isinstance(test_case, dict):
            input_data = test_case.get('input_data', test_case)
        else:
            return CDSSResult(
                warning_level="error",
                message="Invalid test case format",
                rule_id="ERROR_001"
            )

        age = input_data.get('age', 0)
        weight = input_data.get('weight', 0.0)
        pregnancy = input_data.get('pregnancy', False)
        medication = input_data.get('medication', '')
        dosage = input_data.get('dosage', 0.0)
        route = input_data.get('route', '')
        # Other medications for interaction check (not in seed cases but used by real HIS)
        other_meds = input_data.get('other_medications', [])

        # Check rules in order of severity
        # 1. Pregnancy contraindications (highest severity)
        result = check_pregnancy_contraindication(pregnancy, medication)
        if result:
            return result

        # 2. Pediatric dosage
        result = check_pediatric_dosage(age, weight, medication, dosage, route)
        if result:
            return result

        # 3. Drug interactions
        if other_meds:
            result = check_drug_interactions(medication, other_meds)
            if result:
                return result

        # No rules triggered - all clear
        return CDSSResult(
            warning_level="ok",
            message="未发现用药问题",
            rule_id="OK_001",
            triggered_rules=["OK_001"],
            metadata={"age": age, "medication": medication}
        )

    def parse_output(self, raw_output: Any) -> CDSSResult:
        """
        Parse raw output into standard CDSSResult format.

        For mock adapter, raw_output is expected to already be in CDSSResult format
        or a dict that can be converted.

        Args:
            raw_output: Raw output from mock CDSS

        Returns:
            CDSSResult in standard format
        """
        if isinstance(raw_output, CDSSResult):
            return raw_output
        elif isinstance(raw_output, dict):
            return CDSSResult.from_dict(raw_output)
        else:
            return CDSSResult(
                warning_level="error",
                message=f"Cannot parse output of type {type(raw_output)}",
                rule_id="ERROR_002"
            )

    def get_rule_info(self) -> RuleMetadata:
        """
        Get metadata about the mock rule engine.

        Returns:
            RuleMetadata for this adapter
        """
        return self._rule_metadata

    def health_check(self) -> bool:
        """
        Perform health check on the mock adapter.

        Returns:
            Always True for mock adapter
        """
        return True