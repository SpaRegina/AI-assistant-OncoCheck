from src.data_processing.treatment_extractor import TreatmentExtractor


def test_extract_treatment_regimen_and_drugs() -> None:
    extractor = TreatmentExtractor()
    text = "Назначено лечение: схема AC, Доксорубицин 60 мг/м2 и Циклофосфамид 600 мг/м2."

    result = extractor.extract(text)

    assert result["regimen_name"] == "AC"
    assert len(result["drugs"]) >= 2
    assert any(drug["drug_name"].lower().startswith("доксор") for drug in result["drugs"])


def test_extract_treatment_without_regimen() -> None:
    extractor = TreatmentExtractor()
    text = "Назначено: Паклитаксел 175 мг/м2 каждые 21 день."

    result = extractor.extract(text)

    assert result["regimen_name"] is None
    assert len(result["drugs"]) == 1
