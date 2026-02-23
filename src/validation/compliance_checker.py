"""Compliance check helpers."""

from __future__ import annotations

from src.models.response import ComplianceStatus


class ComplianceChecker:
    """Check compliance between treatment and retrieved guidelines."""

    def check_compliance(self, patient, treatment, guidelines) -> dict:
        issues: list[dict] = []

        regimen_name = treatment.lines[0].regimen_name if treatment.lines else ""
        guideline_text = " ".join(item.get("text", "") for item in guidelines).lower()

        if guidelines and regimen_name and regimen_name.lower() not in guideline_text:
            issues.append(
                {
                    "severity": "warning",
                    "category": "regimen",
                    "description": f"Схема {regimen_name} не найдена в релевантных выдержках рекомендаций.",
                    "recommendation": "Проверьте выбор схемы относительно клинических гайдлайнов.",
                }
            )

        for line in treatment.lines:
            for drug in line.drugs:
                drug_name = drug.drug_name.lower()
                if "доксорубицин" in drug_name and drug.dose > 80:
                    issues.append(
                        {
                            "severity": "critical",
                            "category": "dose",
                            "description": f"Высокая доза {drug.drug_name}: {drug.dose} {drug.unit}.",
                            "recommendation": "Проверьте корректность дозировки по рекомендациям.",
                        }
                    )

                if patient.performance_status.value == "4" and "доксорубицин" in drug_name:
                    issues.append(
                        {
                            "severity": "critical",
                            "category": "contraindication",
                            "description": "При ECOG 4 интенсивная терапия может быть противопоказана.",
                            "recommendation": "Рассмотрите альтернативную или паллиативную стратегию.",
                        }
                    )

        has_critical = any(item["severity"] == "critical" for item in issues)
        has_warning = any(item["severity"] == "warning" for item in issues)

        if not guidelines:
            status = ComplianceStatus.INSUFFICIENT_DATA
        elif has_critical:
            status = ComplianceStatus.NON_COMPLIANT
        elif has_warning:
            status = ComplianceStatus.PARTIAL
        else:
            status = ComplianceStatus.COMPLIANT

        return {"status": status, "issues": issues}
