from src.data_processing.embeddings_generator import EmbeddingsGenerator


def test_generate_embeddings_returns_vectors() -> None:
    generator = EmbeddingsGenerator()
    texts = ["Рак молочной железы", "Химиотерапия AC"]

    vectors = generator.generate_embeddings(texts)

    assert len(vectors) == len(texts)
    assert all(isinstance(vector, list) for vector in vectors)
    assert all(len(vector) > 0 for vector in vectors)


def test_generate_embeddings_is_deterministic_for_same_text() -> None:
    generator = EmbeddingsGenerator()
    text = ["Одинаковый текст"]

    first = generator.generate_embeddings(text)[0]
    second = generator.generate_embeddings(text)[0]

    assert first == second


def test_generate_embeddings_handles_empty_input() -> None:
    generator = EmbeddingsGenerator()
    assert generator.generate_embeddings([]) == []
