"""Response generation module."""

from __future__ import annotations

from src.models.response import ComplianceStatus, VerificationResult


class ResponseGenerator:
    """Generate verification result from clinical context."""

    async def generate(self, patient, treatment, context: list[dict]) -> VerificationResult:
        if not context:
            status = ComplianceStatus.INSUFFICIENT_DATA
            summary = "Недостаточно данных из клинических рекомендаций для уверенной оценки."
            confidence = 0.35
        else:
            context_text = " ".join(item.get("text", "") for item in context).lower()
            if any(keyword in context_text for keyword in ["противопоказ", "не рекоменд", "недопустим"]):
                status = ComplianceStatus.NON_COMPLIANT
                summary = "Найдены потенциальные несоответствия клиническим рекомендациям."
                confidence = 0.88
            else:
                status = ComplianceStatus.COMPLIANT
                summary = "Схема лечения в целом соответствует найденным рекомендациям."
                confidence = 0.9

        regimen = treatment.lines[0].regimen_name if treatment.lines else "не указана"
        doctor_analysis = (
            f"Пациент: {patient.patient_id}. Диагноз: {patient.diagnosis}. "
            f"Проверенная схема: {regimen}. Статус: {status.value}."
        )
        patient_explanation = (
            "Мы сравнили ваш план лечения с актуальными рекомендациями. "
            "На текущем этапе серьезных расхождений не выявлено."
            if status == ComplianceStatus.COMPLIANT
            else "Мы нашли моменты, которые врачу стоит дополнительно проверить по клиническим рекомендациям."
        )

        return VerificationResult(
            patient_id=patient.patient_id,
            plan_id=treatment.plan_id,
            compliance_status=status,
            overall_summary=summary,
            issues=[],
            detailed_analysis_doctor=doctor_analysis,
            alternative_regimens=[],
            patient_explanation=patient_explanation,
            confidence_level=confidence,
        )
