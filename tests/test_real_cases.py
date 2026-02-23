from datetime import date

from src.models.patient import PatientCase, PerformanceStatus
from src.models.response import ComplianceStatus
from src.models.treatment import DrugDose, TreatmentLine, TreatmentPlan
from src.validation.compliance_checker import ComplianceChecker


def test_real_case_like_high_dose_alert() -> None:
    patient = PatientCase(
        patient_id="REAL001",
        diagnosis="Рак молочной железы",
        stage="IIA",
        performance_status=PerformanceStatus.ECOG_1,
    )

    treatment = TreatmentPlan(
        plan_id="REALPLAN001",
        patient_id="REAL001",
        lines=[
            TreatmentLine(
                line_number=1,
                regimen_name="AC",
                drugs=[
                    DrugDose(
                        drug_name="Доксорубицин",
                        dose=120,
                        unit="мг/м2",
                        route="в/в",
                        frequency="день 1",
                    )
                ],
                cycle_length_days=21,
                number_of_cycles=4,
            )
        ],
        start_date=date.today(),
    )

    checker = ComplianceChecker()
    result = checker.check_compliance(
        patient=patient,
        treatment=treatment,
        guidelines=[{"text": "Схема AC при РМЖ"}],
    )

    assert result["status"] == ComplianceStatus.NON_COMPLIANT
    assert any(item["category"] == "dose" for item in result["issues"])


def test_real_case_like_insufficient_data() -> None:
    patient = PatientCase(
        patient_id="REAL002",
        diagnosis="Редкая нозология",
        stage="IV",
        performance_status=PerformanceStatus.ECOG_2,
    )

    treatment = TreatmentPlan(
        plan_id="REALPLAN002",
        patient_id="REAL002",
        lines=[],
        start_date=date.today(),
    )

    checker = ComplianceChecker()
    result = checker.check_compliance(patient=patient, treatment=treatment, guidelines=[])

    assert result["status"] == ComplianceStatus.INSUFFICIENT_DATA
