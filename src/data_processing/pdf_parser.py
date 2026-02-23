"""PDF and DOCX parsing utilities for clinical recommendations."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from docx import Document
from PyPDF2 import PdfReader

ICD10_PATTERN = re.compile(r"\b[A-ZА-Я][0-9]{2}(?:\.[0-9A-ZА-Я]{1,2})?\b")
YEAR_PATTERN = re.compile(r"\b(20[0-9]{2})\b")


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _extract_icd10_codes(text: str) -> list[str]:
    return sorted(set(ICD10_PATTERN.findall(text.upper())))


def _detect_source(text: str, file_name: str) -> str:
    name = file_name.lower()
    combined = f"{name} {text[:2000].lower()}"
    if "nccn" in combined:
        return "NCCN"
    if "esmo" in combined:
        return "ESMO"
    if "russco" in combined:
        return "RUSSCO"
    return "Минздрав РФ"


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract text from PDF file.

    Args:
        pdf_path: Absolute or relative path to PDF.

    Returns:
        Extracted plain text.
    """

    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    reader = PdfReader(str(path))
    pages: list[str] = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        if page_text.strip():
            pages.append(page_text)
    return _normalize_text("\n".join(pages))


def extract_text_from_docx(docx_path: str) -> str:
    """Extract text from DOCX file.

    Args:
        docx_path: Absolute or relative path to DOCX.

    Returns:
        Extracted plain text.
    """

    path = Path(docx_path)
    if not path.exists():
        raise FileNotFoundError(f"DOCX not found: {docx_path}")

    document = Document(str(path))
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    return _normalize_text("\n".join(paragraphs))


def extract_metadata(file_path: str) -> dict[str, Any]:
    """Extract metadata from clinical guideline file.

    Returns normalized metadata regardless of file type.
    """

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    suffix = path.suffix.lower()
    if suffix == ".pdf":
        text = extract_text_from_pdf(str(path))
    elif suffix == ".docx":
        text = extract_text_from_docx(str(path))
    else:
        raise ValueError(f"Unsupported file format: {suffix}")

    text_sample = text[:12000]
    years = [int(y) for y in YEAR_PATTERN.findall(text_sample)]

    return {
        "filename": path.name,
        "file_path": str(path),
        "extension": suffix,
        "source": _detect_source(text_sample, path.name),
        "icd10_codes": _extract_icd10_codes(text_sample),
        "approved_year": max(years) if years else None,
        "text_length": len(text),
    }
