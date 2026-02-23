"""Treatment line extraction from free-text medical records."""

from __future__ import annotations

import re
from typing import Any, Dict, List

DRUG_PATTERN = re.compile(
    r"([А-ЯA-Z][А-ЯA-Za-z\-]{2,})\s*(\d+(?:[.,]\d+)?)\s*(мг/м2|мг/кг|мг|г)",
    re.IGNORECASE,
)
REGIMEN_PATTERN = re.compile(r"\bсхема\s*[:\-]?\s*([A-Z]{2,6})\b", re.IGNORECASE)


class TreatmentExtractor:
    """Extract treatment regimen details from unstructured text."""

    def extract(self, text: str) -> Dict[str, Any]:
        normalized = re.sub(r"\s+", " ", text).strip()
        regimen = self._extract_regimen(normalized)
        drugs = self._extract_drugs(normalized)

        return {
            "regimen_name": regimen,
            "drugs": drugs,
            "raw_treatment": normalized,
        }

    def _extract_regimen(self, text: str) -> str | None:
        match = REGIMEN_PATTERN.search(text)
        if match:
            return match.group(1).upper()
        return None

    def _extract_drugs(self, text: str) -> List[Dict[str, Any]]:
        drugs: List[Dict[str, Any]] = []
        for name, dose, unit in DRUG_PATTERN.findall(text):
            drugs.append(
                {
                    "drug_name": name.strip(),
                    "dose": float(dose.replace(",", ".")),
                    "unit": unit,
                }
            )
        return drugs
