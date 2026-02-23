from datetime import date

import pytest
from pydantic import ValidationError

from src.models.patient import PatientCase, PerformanceStatus
from src.models.response import ComplianceStatus, VerificationResult
from src.models.treatment import DrugDose, TreatmentLine, TreatmentPlan


def test_patient_case_validation() -> None:
    patient = PatientCase(
        patient_id="PAT001",
        diagnosis="Рак молочной железы",
        icd10_code="C50.9",
        stage="IIA",
        performance_status=PerformanceStatus.ECOG_1,
    )

    assert patient.patient_id == "PAT001"
    assert patient.performance_status == PerformanceStatus.ECOG_1


def test_treatment_plan_validation() -> None:
    drug = DrugDose(
        drug_name="Доксорубицин",
        dose=60,
        unit="мг/м2",
        route="в/в",
        frequency="день 1",
    )
    line = TreatmentLine(
        line_number=1,
        regimen_name="AC",
        drugs=[drug],
        cycle_length_days=21,
        number_of_cycles=4,
    )
    plan = TreatmentPlan(
        plan_id="PLAN001",
        patient_id="PAT001",
        lines=[line],
        start_date=date.today(),
    )

    assert plan.lines[0].regimen_name == "AC"
    assert plan.lines[0].drugs[0].dose == 60


def test_verification_result_model() -> None:
    result = VerificationResult(
        patient_id="PAT001",
        plan_id="PLAN001",
        compliance_status=ComplianceStatus.COMPLIANT,
        overall_summary="План соответствует рекомендациям",
        detailed_analysis_doctor="Подробный анализ",
        patient_explanation="Лечение соответствует стандартам",
        confidence_level=0.95,
    )

    assert result.compliance_status == ComplianceStatus.COMPLIANT
    assert result.confidence_level == 0.95


def test_invalid_patient_status() -> None:
    with pytest.raises(ValidationError):
        PatientCase(
            patient_id="PAT001",
            diagnosis="Рак",
            stage="II",
            performance_status="invalid",
        )
