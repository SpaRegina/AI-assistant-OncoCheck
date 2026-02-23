from src.data_processing.medical_record_parser import MedicalRecordParser


def test_parse_record_extracts_core_fields() -> None:
    parser = MedicalRecordParser()
    text = (
        "Основной диагноз: Рак молочной железы C50.9. "
        "IIA стадия. ECOG 1. "
        "Сопутствующие: гипертония, сахарный диабет. "
        "Назначено лечение: схема AC."
    )

    result = parser.parse_record(text)

    assert "C50.9" in result["icd10_codes"]
    assert result["stage"] == "IIA"
    assert result["ecog"] == "1"
    assert result["diagnosis"]


def test_parse_record_handles_unstructured_text() -> None:
    parser = MedicalRecordParser()
    text = "Пациентка получает лечение, ECOG:2, диагноз C34.1, данные анализов без особенностей."

    result = parser.parse_record(text)

    assert "C34.1" in result["icd10_codes"]
    assert result["ecog"] == "2"
