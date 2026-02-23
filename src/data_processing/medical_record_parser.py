"""Parser for heterogeneous medical record histories."""

from __future__ import annotations

import re
from typing import Any, Dict

ICD10_PATTERN = re.compile(r"\b([A-ZА-Я][0-9]{2}(?:\.[0-9A-ZА-Я]{1,2})?)\b")
ECOG_PATTERN = re.compile(r"ECOG\s*[:=]?\s*([0-4])", re.IGNORECASE)
STAGE_PATTERN = re.compile(r"\b([IVX]{1,3}[ABCabcАБВГабвг]?)\s*(?:стад|ст\.?)", re.IGNORECASE)

SECTION_PATTERNS = {
    "diagnosis": ["диагноз", "основной диагноз"],
    "anamnesis": ["анамнез", "история заболевания"],
    "labs": ["анализ", "лаборатор", "молекуляр"],
    "treatment": ["лечение", "терапия", "назначен", "схема"],
    "comorbidities": ["сопутств", "коморб"],
}


class MedicalRecordParser:
    """Parse clinical history text with varying structure into normalized dict."""

    def parse_record(self, text: str) -> Dict[str, Any]:
        normalized = self._normalize(text)
        sections = self._extract_sections(normalized)

        diagnosis_text = sections.get("diagnosis") or normalized
        treatment_text = sections.get("treatment") or normalized

        return {
            "raw_text": normalized,
            "diagnosis": self._extract_diagnosis(diagnosis_text),
            "icd10_codes": self._extract_icd10(normalized),
            "stage": self._extract_stage(normalized),
            "ecog": self._extract_ecog(normalized),
            "anamnesis": sections.get("anamnesis", ""),
            "labs": sections.get("labs", ""),
            "treatment_text": treatment_text,
            "comorbidities": self._extract_comorbidities(sections.get("comorbidities", "")),
            "sections": sections,
        }

    def _normalize(self, text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    def _extract_sections(self, text: str) -> Dict[str, str]:
        section_hits: list[tuple[int, str]] = []
        lowered = text.lower()

        for section_name, keywords in SECTION_PATTERNS.items():
            for keyword in keywords:
                idx = lowered.find(keyword)
                if idx != -1:
                    section_hits.append((idx, section_name))
                    break

        section_hits.sort(key=lambda item: item[0])
        sections: Dict[str, str] = {}
        for i, (start_idx, section_name) in enumerate(section_hits):
            end_idx = section_hits[i + 1][0] if i + 1 < len(section_hits) else len(text)
            sections[section_name] = text[start_idx:end_idx].strip()
        return sections

    def _extract_diagnosis(self, text: str) -> str:
        markers = ["диагноз", "основной диагноз"]
        lowered = text.lower()
        for marker in markers:
            idx = lowered.find(marker)
            if idx != -1:
                snippet = text[idx + len(marker) :].strip(" :.-")
                return snippet[:250].strip()
        return text[:250].strip()

    def _extract_icd10(self, text: str) -> list[str]:
        codes = sorted(set(ICD10_PATTERN.findall(text.upper())))
        
        # If no explicit ICD codes found, try to infer from diagnosis
        if not codes:
            text_lower = text.lower()
            # Map common cancer types to ICD codes
            icd_inference = {
                "молочн": "C50",
                "легк": "C34",
                "желуд": "C16",
                "толст": "C18",
                "ободоч": "C18",
                "прям": "C20",
                "рект": "C20",
                "почк": "C64",
                "прост": "C61",
                "меланом": "C43",
                "лимфом": "C85",
                "лейкоз": "C95",
            }
            for keyword, icd_code in icd_inference.items():
                if keyword in text_lower:
                    codes.append(icd_code)
                    break
        
        return codes

    def _extract_stage(self, text: str) -> str | None:
        match = STAGE_PATTERN.search(text)
        if not match:
            return None
        return match.group(1).upper()

    def _extract_ecog(self, text: str) -> str | None:
        match = ECOG_PATTERN.search(text)
        if not match:
            return None
        return match.group(1)

    def _extract_comorbidities(self, text: str) -> list[str]:
        if not text:
            return []
        parts = re.split(r"[,;]", text)
        cleaned = [part.strip(" .:-") for part in parts if len(part.strip()) > 2]
        return cleaned[:10]
