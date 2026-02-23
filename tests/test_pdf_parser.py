from pathlib import Path

from src.data_processing.pdf_parser import extract_metadata, extract_text_from_docx, extract_text_from_pdf


def _find_sample_file(extension: str) -> Path | None:
    data_dir = Path("Клинические_рекомендации_РФ")
    if not data_dir.exists():
        data_dir = Path("data/Клинические_рекомендации_РФ")
    if not data_dir.exists():
        return None

    files = sorted(data_dir.glob(f"*{extension}"))
    return files[0] if files else None


def test_extract_text_from_pdf() -> None:
    sample_pdf = _find_sample_file(".pdf")
    if sample_pdf is None:
        return

    text = extract_text_from_pdf(str(sample_pdf))
    assert isinstance(text, str)
    assert len(text) > 0


def test_extract_text_from_docx() -> None:
    sample_docx = _find_sample_file(".docx")
    if sample_docx is None:
        return

    text = extract_text_from_docx(str(sample_docx))
    assert isinstance(text, str)
    assert len(text) > 0


def test_extract_metadata_from_pdf_or_docx() -> None:
    sample_file = _find_sample_file(".pdf") or _find_sample_file(".docx")
    if sample_file is None:
        return

    metadata = extract_metadata(str(sample_file))
    assert metadata["filename"] == sample_file.name
    assert metadata["extension"] in {".pdf", ".docx"}
    assert "source" in metadata
    assert "icd10_codes" in metadata
