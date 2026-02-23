"""Treatment validation entrypoint."""

from __future__ import annotations

from src.models.response import VerificationIssue, VerificationResult
from src.rag.retriever import GuidelineRetriever
from src.validation.compliance_checker import ComplianceChecker


class TreatmentValidator:
    """Validate treatment plan against clinical recommendations."""

    def __init__(self, retriever: GuidelineRetriever | None = None, checker: ComplianceChecker | None = None):
        self.retriever = retriever or GuidelineRetriever()
        self.checker = checker or ComplianceChecker()

    def validate(self, patient, treatment) -> VerificationResult:
        regimen_name = treatment.lines[0].regimen_name if treatment.lines else ""
        query = f"{patient.diagnosis} {regimen_name}".strip()

        guidelines = self.retriever.retrieve(
            query=query,
            filters={"source": "Минздрав РФ"},
            top_k=5,
        )
        compliance = self.checker.check_compliance(patient=patient, treatment=treatment, guidelines=guidelines)

        issues = [
            VerificationIssue(
                severity=item["severity"],
                category=item["category"],
                description=item["description"],
                recommendation=item["recommendation"],
                references=[],
            )
            for item in compliance["issues"]
        ]

        status = compliance["status"]
        summary_map = {
            "compliant": "План соответствует текущим клиническим рекомендациям.",
            "partial_compliance": "Выявлены частичные отклонения, требуется экспертная проверка.",
            "non_compliant": "Выявлены критические несоответствия клиническим рекомендациям.",
            "insufficient_data": "Недостаточно данных для однозначного решения.",
        }
        summary = summary_map[status.value]

        return VerificationResult(
            patient_id=patient.patient_id,
            plan_id=treatment.plan_id,
            compliance_status=status,
            overall_summary=summary,
            issues=issues,
            detailed_analysis_doctor=(
                f"Проверка по диагнозу '{patient.diagnosis}'. "
                f"Найдено несоответствий: {len(issues)}."
            ),
            alternative_regimens=[],
            patient_explanation=(
                "План лечения проверен автоматически. Обсудите итог с лечащим врачом перед любыми решениями."
            ),
            confidence_level=0.85 if guidelines else 0.35,
        )
