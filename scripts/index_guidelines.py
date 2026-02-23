"""Index clinical guidelines into ChromaDB."""

from __future__ import annotations

from pathlib import Path

from config.settings import get_settings
from src.data_processing.embeddings_generator import EmbeddingsGenerator
from src.data_processing.pdf_parser import extract_metadata, extract_text_from_docx, extract_text_from_pdf
from src.data_processing.text_chunker import chunk_document
from src.database.vector_store import VectorStore


def _resolve_guidelines_dir() -> Path:
    candidates = [
        Path("Клинические_рекомендации_РФ"),
        Path("data/Клинические_рекомендации_РФ"),
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_dir():
            return candidate
    raise FileNotFoundError("Could not find 'Клинические_рекомендации_РФ' directory")


def index_guidelines() -> int:
    settings = get_settings()
    guidelines_dir = _resolve_guidelines_dir()

    store = VectorStore(persist_directory=settings.chroma_persist_directory)
    store.create_collection("clinical_guidelines")

    embedder = EmbeddingsGenerator(model_name=settings.embeddings_model)

    total_chunks = 0
    for path in sorted(guidelines_dir.iterdir()):
        if path.suffix.lower() not in {".pdf", ".docx"}:
            continue

        if path.suffix.lower() == ".pdf":
            text = extract_text_from_pdf(str(path))
        else:
            text = extract_text_from_docx(str(path))

        if not text.strip():
            continue

        metadata = extract_metadata(str(path))
        chunks = chunk_document(text, chunk_size=settings.chunk_size, overlap=settings.chunk_overlap)
        if not chunks:
            continue

        chunk_metadatas = []
        for index, _ in enumerate(chunks):
            chunk_metadatas.append(
                {
                    "filename": metadata["filename"],
                    "source": metadata["source"],
                    "extension": metadata["extension"],
                    "chunk_index": index,
                }
            )

        embeddings = embedder.generate_embeddings(chunks)
        store.add_documents(chunks, embeddings, chunk_metadatas)
        total_chunks += len(chunks)

    return total_chunks


if __name__ == "__main__":
    count = index_guidelines()
    print(f"Indexed chunks: {count}")
