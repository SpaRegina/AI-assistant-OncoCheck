from src.data_processing.text_chunker import chunk_document


def test_chunk_document_basic() -> None:
    text = "Это первое предложение. Это второе предложение. Это третье предложение."
    chunks = chunk_document(text, chunk_size=40, overlap=10)

    assert len(chunks) >= 2
    assert all(chunk.strip() for chunk in chunks)


def test_chunk_document_invalid_params() -> None:
    try:
        chunk_document("text", chunk_size=0, overlap=0)
        assert False, "Expected ValueError for chunk_size=0"
    except ValueError:
        assert True
