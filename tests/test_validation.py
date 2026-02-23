from datetime import date

from src.models.patient import PatientCase, PerformanceStatus
from src.models.response import ComplianceStatus
from src.models.treatment import DrugDose, TreatmentLine, TreatmentPlan
from src.validation.compliance_checker import ComplianceChecker


class _StaticRetriever:
    def __init__(self, docs):
        self.docs = docs

    def retrieve(self, query: str, filters: dict | None = None, top_k: int = 5):
        return self.docs[:top_k]


def _build_patient(ecog: PerformanceStatus = PerformanceStatus.ECOG_1) -> PatientCase:
    return PatientCase(
        patient_id="PAT001",
        diagnosis="Рак молочной железы",
        stage="IIA",
        performance_status=ecog,
    )


def _build_treatment(dose: float = 60) -> TreatmentPlan:
    return TreatmentPlan(
        plan_id="PLAN001",
        patient_id="PAT001",
        lines=[
            TreatmentLine(
                line_number=1,
                regimen_name="AC",
                drugs=[
                    DrugDose(
                        drug_name="Доксорубицин",
                        dose=dose,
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


def test_compliance_checker_detects_critical_issue() -> None:
    checker = ComplianceChecker()
    patient = _build_patient(ecog=PerformanceStatus.ECOG_4)
    treatment = _build_treatment(dose=100)
    guidelines = [{"text": "Схема AC может применяться по показаниям."}]

    result = checker.check_compliance(patient=patient, treatment=treatment, guidelines=guidelines)

    assert result["status"] == ComplianceStatus.NON_COMPLIANT
    assert any(item["severity"] == "critical" for item in result["issues"])


def test_treatment_validator_returns_result() -> None:
    from src.validation.treatment_validator import TreatmentValidator

    patient = _build_patient()
    treatment = _build_treatment()
    retriever = _StaticRetriever([{"text": "Схема AC рекомендована при РМЖ."}])

    validator = TreatmentValidator(retriever=retriever)
    result = validator.validate(patient=patient, treatment=treatment)

    assert result.patient_id == "PAT001"
    assert result.plan_id == "PLAN001"
    assert result.compliance_status in {
        ComplianceStatus.COMPLIANT,
        ComplianceStatus.PARTIAL,
        ComplianceStatus.NON_COMPLIANT,
        ComplianceStatus.INSUFFICIENT_DATA,
    }
