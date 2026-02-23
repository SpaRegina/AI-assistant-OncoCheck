from pathlib import Path

from src.data_processing.embeddings_generator import EmbeddingsGenerator
from src.database.vector_store import VectorStore


def test_collection_creation(tmp_path: Path) -> None:
    db_path = tmp_path / "chroma"
    store = VectorStore(persist_directory=str(db_path))

    collection = store.create_collection("test_guidelines")

    assert collection is not None


def test_add_documents_and_search(tmp_path: Path) -> None:
    db_path = tmp_path / "chroma"
    store = VectorStore(persist_directory=str(db_path))
    store.create_collection("test_guidelines")

    generator = EmbeddingsGenerator()
    docs = [
        "Рак молочной железы лечится химиотерапией по схеме AC",
        "Рак легкого часто требует таргетной терапии",
    ]
    embeddings = generator.generate_embeddings(docs)
    metadatas = [
        {"source": "Минздрав РФ", "disease": "РМЖ"},
        {"source": "Минздрав РФ", "disease": "Рак легкого"},
    ]

    assert store.add_documents(docs, embeddings, metadatas) is True

    results = store.search("химиотерапия рак молочной железы", top_k=1)
    assert len(results) == 1
    assert "text" in results[0]
    assert "metadata" in results[0]


def test_search_by_metadata(tmp_path: Path) -> None:
    db_path = tmp_path / "chroma"
    store = VectorStore(persist_directory=str(db_path))
    store.create_collection("test_guidelines")

    generator = EmbeddingsGenerator()
    docs = ["Документ про РМЖ", "Документ про NCCN"]
    embeddings = generator.generate_embeddings(docs)
    metadatas = [
        {"source": "Минздрав РФ"},
        {"source": "NCCN"},
    ]

    store.add_documents(docs, embeddings, metadatas)

    results = store.search_by_metadata({"source": "Минздрав РФ"})
    assert len(results) == 1
    assert results[0]["metadata"]["source"] == "Минздрав РФ"
