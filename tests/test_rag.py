from datetime import date

import pytest

from src.data_processing.embeddings_generator import EmbeddingsGenerator
from src.models.patient import PatientCase, PerformanceStatus
from src.models.treatment import DrugDose, TreatmentLine, TreatmentPlan
from src.rag.generator import ResponseGenerator
from src.rag.prompts import DOCTOR_ANALYSIS_PROMPT
from src.rag.reranker import Reranker
from src.rag.retriever import GuidelineRetriever
from src.database.vector_store import VectorStore


def _build_seeded_store(tmp_path):
    store = VectorStore(persist_directory=str(tmp_path / "chroma_rag"))
    store.create_collection("test_guidelines")

    docs = [
        "Схема AC рекомендована при раке молочной железы IIA стадии.",
        "При ECOG 4 интенсивная химиотерапия может быть противопоказана.",
    ]
    metadatas = [
        {"source": "Минздрав РФ", "disease": "РМЖ"},
        {"source": "Минздрав РФ", "disease": "РМЖ"},
    ]
    embeddings = EmbeddingsGenerator().generate_embeddings(docs)
    store.add_documents(docs, embeddings, metadatas)
    return store


@pytest.mark.asyncio
async def test_retriever_reranker_generator_flow(tmp_path) -> None:
    store = _build_seeded_store(tmp_path)
    retriever = GuidelineRetriever(vector_store=store, collection_name="test_guidelines")
    reranker = Reranker()
    generator = ResponseGenerator()

    patient = PatientCase(
        patient_id="TEST001",
        diagnosis="Рак молочной железы",
        stage="IIA",
        performance_status=PerformanceStatus.ECOG_1,
    )
    treatment = TreatmentPlan(
        plan_id="PLAN001",
        patient_id="TEST001",
        lines=[
            TreatmentLine(
                line_number=1,
                regimen_name="AC",
                drugs=[
                    DrugDose(
                        drug_name="Доксорубицин",
                        dose=60,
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

    retrieved = retriever.retrieve("рак молочной железы схема AC", filters={"disease": "РМЖ"}, top_k=5)
    assert len(retrieved) > 0

    reranked = reranker.rerank("рак молочной железы схема AC", retrieved, top_k=2)
    assert len(reranked) <= 2
    assert all("score" in item for item in reranked)

    result = await generator.generate(patient, treatment, reranked)
    assert result.patient_id == "TEST001"
    assert result.plan_id == "PLAN001"
    assert result.overall_summary
    assert 0 <= result.confidence_level <= 1


def test_prompt_formatting() -> None:
    formatted = DOCTOR_ANALYSIS_PROMPT.format(
        patient_info="Пациент с РМЖ IIA",
        treatment_plan="Схема AC",
        guidelines_context="Рекомендации Минздрава РФ",
    )
    assert "Пациент с РМЖ IIA" in formatted
    assert "Схема AC" in formatted
