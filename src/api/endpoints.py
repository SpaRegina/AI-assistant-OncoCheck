"""API route definitions."""

from __future__ import annotations

import csv
import re
import tempfile
from datetime import date
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from src.data_processing.medical_record_parser import MedicalRecordParser
from src.data_processing.pdf_parser import extract_text_from_docx, extract_text_from_pdf
from src.data_processing.treatment_extractor import TreatmentExtractor
from src.llm.openrouter_client import OpenRouterClient
from src.models.patient import PatientCase
from src.models.treatment import TreatmentPlan
from src.rag.retriever import GuidelineRetriever
from src.validation.treatment_validator import TreatmentValidator

router = APIRouter(prefix="/api/v1", tags=["verification"])
validator = TreatmentValidator()
medical_record_parser = MedicalRecordParser()
treatment_extractor = TreatmentExtractor()
openrouter_client = OpenRouterClient()
guideline_retriever = GuidelineRetriever()
MIN_GUIDELINE_RELEVANCE_SCORE = 0.22
GENERIC_ONCOLOGY_TOKENS = {
    "рак",
    "cancer",
    "tumor",
    "tumour",
    "злокачественный",
    "карцинома",
    "аденокарцинома",
    "стадия",
    "stage",
    "онкология",
    "метастазы",
    "mts",
}
_GUIDELINE_MAPPING_CACHE: list[dict[str, str]] | None = None
SITE_MARKERS: dict[str, set[str]] = {
    "breast": {"молочн", "грудн", "mamm", "breast", "c50", "железы молочной", "молочной железы"},
    "lung": {"легк", "бронх", "c34", "pulmo", "lung", "трахеи", "legk", "bronh"},
    "stomach": {"желуд", "gastric", "stomach", "c16", "zhelud"},
    "colon": {"ободоч", "толст", "киш", "colon", "colorectal", "c18", "c19", "c20", "kishk", "obodoch", "рект", "rektosigmoid", "прям"},
    "kidney": {"почка", "почк", "renal", "kidney", "c64", "c65", "pochk", "pochki"},
    "prostate": {"прост", "prostate", "c61", "predstat"},
    "melanoma": {"меланом", "melanoma", "кож", "c43", "kozhi"},
    "lymphoma": {"лимфом", "lymphoma", "hodgkin", "ходжкин", "c81", "c82", "c83", "c84", "c85", "limfom", "limfomy"},
    "leukemia": {"лейкоз", "leukemia", "c91", "c92", "c93", "c94", "c95", "lejkoz", "mielodisplast", "myelodys"},
}


def _tokenize(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-zA-Zа-яА-Я0-9]{3,}", text.lower())
        if token not in GENERIC_ONCOLOGY_TOKENS
    }


def _infer_primary_site(text: str) -> str | None:
    lowered = text.lower()
    site_scores: dict[str, int] = {}
    
    for site, markers in SITE_MARKERS.items():
        score = 0
        for marker in markers:
            if marker in lowered:
                # Longer markers get higher weight (more specific)
                score += len(marker)
        if score > 0:
            site_scores[site] = score
    
    if not site_scores:
        return None
    
    # Return site with highest score
    return max(site_scores.items(), key=lambda x: x[1])[0]


def _chunk_matches_primary_site(chunk: dict, primary_site: str | None) -> bool:
    if not primary_site:
        return True

    metadata = chunk.get("metadata") or {}
    source = str(metadata.get("source") or "")
    filename = str(metadata.get("filename") or "")
    text = str(chunk.get("text") or "")
    metadata_haystack = f"{filename} {source}".lower()
    metadata_site = _infer_primary_site(metadata_haystack)

    # Prefer source-level metadata (filename/source) when available.
    if metadata_site is not None:
        return metadata_site == primary_site

    haystack = f"{filename} {source} {text}".lower()
    chunk_site = _infer_primary_site(haystack)

    # Keep uncertain chunks; reject only explicitly conflicting sites.
    if chunk_site is None:
        return True
    return chunk_site == primary_site


def _is_same_primary_site_chunk(chunk: dict, primary_site: str | None) -> bool:
    if not primary_site:
        return False
    metadata = chunk.get("metadata") or {}
    source = str(metadata.get("source") or "")
    filename = str(metadata.get("filename") or "")
    text = str(chunk.get("text") or "")
    metadata_haystack = f"{filename} {source}".lower()
    metadata_site = _infer_primary_site(metadata_haystack)
    if metadata_site is not None:
        return metadata_site == primary_site

    haystack = f"{filename} {source} {text}".lower()
    return _infer_primary_site(haystack) == primary_site


def _is_relevant_chunk(chunk: dict, query: str, diagnosis: str, stage: str, primary_site: str | None) -> bool:
    text = str(chunk.get("text") or "").strip()
    if not text:
        return False

    if not _chunk_matches_primary_site(chunk=chunk, primary_site=primary_site):
        return False

    score = chunk.get("score")
    if score is not None:
        try:
            if float(score) >= MIN_GUIDELINE_RELEVANCE_SCORE:
                return True
        except (TypeError, ValueError):
            pass
    else:
        # If retriever does not provide score, trust retriever ranking and keep chunk.
        return True

    # Fallback for low/unknown score: require minimal lexical overlap with the clinical query.
    query_tokens = _tokenize(f"{query} {diagnosis} {stage}")
    text_tokens = _tokenize(text)
    overlap = query_tokens.intersection(text_tokens)
    return len(overlap) >= 2


def _extract_text_from_upload(upload: UploadFile) -> str:
    suffix = Path(upload.filename or "").suffix.lower()
    raw_bytes = upload.file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail=f"Файл '{upload.filename}' пустой.")

    if suffix in {".txt", ".md"}:
        return raw_bytes.decode("utf-8", errors="ignore")

    if suffix == ".pdf":
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(raw_bytes)
            temp_path = temp_file.name
        try:
            return extract_text_from_pdf(temp_path)
        finally:
            Path(temp_path).unlink(missing_ok=True)

    if suffix == ".docx":
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(raw_bytes)
            temp_path = temp_file.name
        try:
            return extract_text_from_docx(temp_path)
        finally:
            Path(temp_path).unlink(missing_ok=True)

    raise HTTPException(
        status_code=400,
        detail=(
            "Неподдерживаемый формат файла. Разрешены только .txt, .md, .pdf, .docx."
        ),
    )


def _resolve_guidelines_dir() -> Path | None:
    candidates = [
        Path("Клинические_рекомендации_РФ"),
        Path("data/Клинические_рекомендации_РФ"),
    ]
    for candidate in candidates:
        if candidate.exists() and candidate.is_dir():
            return candidate
    return None


def _load_full_guideline_text(filename: str) -> str:
    if not filename:
        return ""

    guidelines_dir = _resolve_guidelines_dir()
    if guidelines_dir is None:
        return ""

    target_path = guidelines_dir / filename
    if not target_path.exists():
        lowered = filename.lower()
        lowered_stem = Path(filename).stem.lower()
        for candidate in guidelines_dir.iterdir():
            if not candidate.is_file():
                continue
            if candidate.name.lower() == lowered or candidate.stem.lower() == lowered_stem:
                target_path = candidate
                break
        else:
            return ""

    suffix = target_path.suffix.lower()
    if suffix == ".pdf":
        return extract_text_from_pdf(str(target_path))
    if suffix == ".docx":
        return extract_text_from_docx(str(target_path))
    if suffix in {".txt", ".md"}:
        return target_path.read_text(encoding="utf-8", errors="ignore")
    return ""


def _load_guideline_mapping() -> list[dict[str, str]]:
    global _GUIDELINE_MAPPING_CACHE
    if _GUIDELINE_MAPPING_CACHE is not None:
        return _GUIDELINE_MAPPING_CACHE

    guidelines_dir = _resolve_guidelines_dir()
    if guidelines_dir is None:
        _GUIDELINE_MAPPING_CACHE = []
        return _GUIDELINE_MAPPING_CACHE

    mapping_path = guidelines_dir / "mapping_guidelines.csv"
    if not mapping_path.exists():
        _GUIDELINE_MAPPING_CACHE = []
        return _GUIDELINE_MAPPING_CACHE

    rows: list[dict[str, str]] = []
    with mapping_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(
                {
                    "disease_name": str(row.get("disease_name") or "").strip(),
                    "icd_codes": str(row.get("icd_codes") or "").strip(),
                    "file_name": str(row.get("file_name") or "").strip(),
                }
            )
    _GUIDELINE_MAPPING_CACHE = rows
    return _GUIDELINE_MAPPING_CACHE


def _select_guideline_filename(history_text: str) -> str | None:
    mapping_rows = _load_guideline_mapping()
    if not mapping_rows:
        return None

    parsed = medical_record_parser.parse_record(history_text)
    diagnosis = str(parsed.get("diagnosis") or "").strip()
    icd_codes = [str(code).lower().replace(" ", "") for code in (parsed.get("icd10_codes") or []) if code]
    primary_site = _infer_primary_site(f"{diagnosis} {history_text[:1200]}")
    diagnosis_tokens = _tokenize(diagnosis or history_text[:500])

    print(f"[DEBUG] Parsed diagnosis: {diagnosis}")
    print(f"[DEBUG] ICD codes: {icd_codes}")
    print(f"[DEBUG] Primary site: {primary_site}")
    print(f"[DEBUG] Diagnosis tokens: {diagnosis_tokens}")

    best_filename = None
    best_score = float("-inf")
    best_row_name = None

    for row in mapping_rows:
        file_name = row.get("file_name") or ""
        if not file_name:
            continue

        disease_name = row.get("disease_name") or ""
        icd_haystack = (row.get("icd_codes") or "").lower().replace(" ", "")
        score = 0.0

        # Strong ICD match: highest priority
        icd_match_count = 0
        for code in icd_codes:
            if code and code in icd_haystack:
                score += 20.0
                icd_match_count += 1

        # Lexical overlap between diagnosis and disease_name
        row_tokens = _tokenize(disease_name)
        lexical_overlap = diagnosis_tokens.intersection(row_tokens)
        score += float(len(lexical_overlap) * 5)

        # Primary site match bonus
        row_site = _infer_primary_site(f"{disease_name} {file_name}")
        if primary_site and row_site == primary_site:
            score += 8.0
        elif primary_site and row_site and row_site != primary_site:
            score -= 10.0

        if score > 0:
            print(f"[DEBUG] Row: {disease_name[:50]} | File: {file_name[:40]} | Score: {score:.1f} (ICD:{icd_match_count}, Lex:{len(lexical_overlap)}, Site:{row_site})")

        if score > best_score:
            best_score = score
            best_filename = file_name
            best_row_name = disease_name

    print(f"[DEBUG] Best match: {best_row_name} -> {best_filename} (score: {best_score})")

    if best_score <= 0 or not best_filename:
        return None

    return best_filename


def _build_patient_case(history_text: str) -> PatientCase:
    parsed = medical_record_parser.parse_record(history_text)
    patient_id = f"UI-{uuid4().hex[:8].upper()}"
    return PatientCase(
        patient_id=patient_id,
        diagnosis=parsed.get("diagnosis") or "Не указан",
        icd10_code=(parsed.get("icd10_codes") or [None])[0],
        stage=parsed.get("stage") or "Не указана",
        performance_status=parsed.get("ecog") or "1",
        comorbidities=parsed.get("comorbidities") or [],
    )


def _build_treatment_plan(treatment_text: str, patient_id: str) -> TreatmentPlan:
    extracted = treatment_extractor.extract(treatment_text)
    raw_drugs = extracted.get("drugs") or []
    drugs = [
        {
            "drug_name": item["drug_name"],
            "dose": item["dose"],
            "unit": item["unit"],
            "route": "не указано",
            "frequency": "не указано",
        }
        for item in raw_drugs
    ]
    lines = [
        {
            "line_number": 1,
            "regimen_name": extracted.get("regimen_name") or "UNKNOWN",
            "drugs": drugs,
            "cycle_length_days": 21,
            "number_of_cycles": 4,
        }
    ]

    return TreatmentPlan(
        plan_id=f"PLAN-{uuid4().hex[:8].upper()}",
        patient_id=patient_id,
        lines=lines,
        start_date=date.today(),
    )


def _structure_guideline_document(full_text: str, diagnosis: str, stage: str | None) -> str:
    """Extract and structure relevant sections from guideline document.
    
    This function identifies key sections (treatment, staging, molecular subtypes)
    and organizes them for better LLM comprehension.
    """
    if not full_text:
        return ""
    
    # Split into paragraphs - handle both newlines and sentence boundaries
    # PDF text may not have newlines, so split by multiple spaces or periods followed by capital letters
    import re
    
    # First try splitting by newlines
    if '\n' in full_text:
        paragraphs = [p.strip() for p in full_text.split('\n') if p.strip() and len(p.strip()) > 30]
    else:
        # No newlines - split by sentence patterns (period + space + capital letter or multiple spaces)
        # This creates pseudo-paragraphs from continuous text
        sentences = re.split(r'(?<=[.!?])\s+(?=[А-ЯA-Z])', full_text)
        # Group sentences into paragraphs of ~200-500 chars
        paragraphs = []
        current_para = ""
        for sentence in sentences:
            if len(current_para) + len(sentence) < 500:
                current_para += " " + sentence if current_para else sentence
            else:
                if len(current_para) > 30:
                    paragraphs.append(current_para.strip())
                current_para = sentence
        if len(current_para) > 30:
            paragraphs.append(current_para.strip())
    
    # Define section markers with priorities
    section_markers = {
        "treatment": {
            "keywords": ["лечение", "терапия", "химиотерапия", "схема", "протокол", "режим", 
                        "неоадъювант", "адъювант", "таргетн", "хирургическ", "операц", "лучев"],
            "priority": 3
        },
        "staging": {
            "keywords": ["стадирование", "классификация", "tnm", "стадия"],
            "priority": 2
        },
        "molecular": {
            "keywords": ["молекулярн", "подтип", "her2", "рецептор", "трижды негативн", 
                        "люминальн", "ki-67", "иммуногистохим"],
            "priority": 2
        },
        "diagnosis": {
            "keywords": ["диагностика", "обследование", "узи", "кт", "мрт", "биопсия"],
            "priority": 1
        }
    }
    
    # Score and categorize paragraphs
    categorized = {section: [] for section in section_markers.keys()}
    categorized["other"] = []
    
    diagnosis_lower = diagnosis.lower()
    stage_lower = stage.lower() if stage else ""
    
    for para in paragraphs:
        para_lower = para.lower()
        best_section = None
        best_score = 0
        
        for section, config in section_markers.items():
            score = 0
            for keyword in config["keywords"]:
                if keyword in para_lower:
                    score += config["priority"]
            
            # Bonus for diagnosis/stage relevance
            if diagnosis_lower and any(token in para_lower for token in _tokenize(diagnosis_lower)):
                score += 2
            if stage_lower and stage_lower in para_lower:
                score += 2
            
            if score > best_score:
                best_score = score
                best_section = section
        
        if best_section and best_score >= 2:
            categorized[best_section].append((best_score, para))
        elif best_score > 0:
            categorized["other"].append((best_score, para))
    
    # Build structured output
    structured_parts = []
    
    # Add treatment section (most important)
    if categorized["treatment"]:
        categorized["treatment"].sort(reverse=True, key=lambda x: x[0])
        treatment_paras = [p for _, p in categorized["treatment"][:20]]
        structured_parts.append("=== РАЗДЕЛ: ЛЕЧЕНИЕ ===\n" + "\n\n".join(treatment_paras))
    
    # Add molecular/staging sections
    if categorized["molecular"]:
        categorized["molecular"].sort(reverse=True, key=lambda x: x[0])
        molecular_paras = [p for _, p in categorized["molecular"][:10]]
        structured_parts.append("=== РАЗДЕЛ: МОЛЕКУЛЯРНЫЕ ПОДТИПЫ ===\n" + "\n\n".join(molecular_paras))
    
    if categorized["staging"]:
        categorized["staging"].sort(reverse=True, key=lambda x: x[0])
        staging_paras = [p for _, p in categorized["staging"][:10]]
        structured_parts.append("=== РАЗДЕЛ: СТАДИРОВАНИЕ ===\n" + "\n\n".join(staging_paras))
    
    # Add diagnosis section if relevant
    if categorized["diagnosis"]:
        categorized["diagnosis"].sort(reverse=True, key=lambda x: x[0])
        diagnosis_paras = [p for _, p in categorized["diagnosis"][:5]]
        structured_parts.append("=== РАЗДЕЛ: ДИАГНОСТИКА ===\n" + "\n\n".join(diagnosis_paras))
    
    result = "\n\n".join(structured_parts)
    
    # If result is too large, trim to ~50KB
    if len(result) > 50000:
        result = result[:50000] + "\n\n[... документ обрезан для оптимизации ...]"
    
    return result


def _build_guidelines_context_and_sources(
    history_text: str,
    latest_treatment_text: str | None = None,
) -> tuple[str, list[dict[str, str]]]:
    _ = latest_treatment_text
    selected_filename = _select_guideline_filename(history_text)
    if not selected_filename:
        print("[DEBUG] No guideline file selected")
        return "", []

    full_text = _load_full_guideline_text(selected_filename)
    print(f"[DEBUG] Loaded guideline text length: {len(full_text)} characters")
    
    if not full_text.strip():
        print("[DEBUG] Guideline context is empty after loading")
        return "", []
    
    # Extract diagnosis and stage for structured extraction
    parsed = medical_record_parser.parse_record(history_text)
    diagnosis = str(parsed.get("diagnosis") or "").strip()
    stage = str(parsed.get("stage") or "").strip() if parsed.get("stage") else None
    
    # Structure the document
    structured_context = _structure_guideline_document(full_text, diagnosis, stage)
    print(f"[DEBUG] Structured context length: {len(structured_context)} characters")
    print(f"[DEBUG] First 500 chars of structured: {structured_context[:500]}")
    
    if not structured_context.strip():
        print("[DEBUG] Structured context is empty")
        return "", []

    return structured_context, [{"title": selected_filename, "source": "Минздрав РФ"}]


def _guideline_context_required_message(role: str, request_type: str) -> str:
    disclaimer = "Необходимо проконсультироваться с лечащим врачом перед принятием клинических решений."
    if role == "doctor":
        return (
            "Вывод: не найден релевантный фрагмент в базе клинических рекомендаций по данному кейсу.\n"
            "Что делать дальше: уточните диагноз/стадию/молекулярный статус в загружаемых документах и повторите анализ.\n"
            "Какие обследования/контроли нужны: добавьте актуальные выписки с гистологией, молекулярными маркерами и последними протоколами лечения.\n"
            "Риски/ограничения: без найденного контекста из базы рекомендаций система не формирует клинический вывод по тактике.\n\n"
            f"{disclaimer}"
        )

    request_label = "плана дальнейшей тактики" if request_type == "next_steps" else "аудита лечения"
    return (
        f"Для {request_label} система обязательно использует базу клинических рекомендаций, но релевантный документ сейчас не найден. "
        "Пожалуйста, добавьте более подробные данные (диагноз, стадию, маркеры, текущую схему) и повторите запрос.\n\n"
        f"{disclaimer}"
    )


def _fallback_clinical_message(role: str, request_type: str, verification_result=None) -> str:
    disclaimer = "Необходимо проконсультироваться с лечащим врачом перед принятием клинических решений."

    if request_type == "next_steps":
        if role == "doctor":
            return (
                "Вывод: требуется актуализация лечебной тактики по современным рекомендациям.\n"
                "Что делать дальше: рассмотреть смену/эскалацию системной терапии с учетом текущего статуса болезни и молекулярного профиля.\n"
                "Какие обследования/контроли нужны: контроль КТ/ПЭТ-КТ, оценка молекулярных маркеров и органной функции перед следующим этапом терапии.\n"
                "Риски/ограничения: удаленная оценка не заменяет очный консилиум.\n\n"
                f"{disclaimer}"
            )
        return (
            "По текущим данным нужно обсудить с онкологом следующий этап лечения и контрольные обследования.\n"
            "Обычно уточняют динамику по КТ/ПЭТ-КТ и при необходимости дополняют анализы перед сменой терапии.\n\n"
            f"{disclaimer}"
        )

    if verification_result is not None and verification_result.compliance_status.value == "compliant":
        verdict = "последнее лечение в целом соответствует современным подходам"
    else:
        verdict = "есть признаки, что последнее лечение требует корректировки по современным стандартам"

    if role == "doctor":
        return (
            f"Вывод: {verdict}.\n"
            "Что делать дальше: уточнить причину прогрессирования и обсудить альтернативные схемы на консилиуме.\n"
            "Какие обследования/контроли нужны: визуализация в динамике, лабораторный мониторинг, пересмотр молекулярного профиля.\n"
            "Риски/ограничения: итог зависит от полноты клинических данных.\n\n"
            f"{disclaimer}"
        )
    return (
        "Нужно проверить, насколько последнее лечение соответствует актуальным рекомендациям, и возможно скорректировать схему.\n"
        "Для этого врачу обычно нужны свежие снимки и результаты анализов в динамике.\n\n"
        f"{disclaimer}"
    )


class VerifyTreatmentRequest(BaseModel):
    patient: PatientCase
    treatment: TreatmentPlan


@router.get("/health")
def api_health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/verify-treatment")
def verify_treatment(payload: VerifyTreatmentRequest) -> dict:
    result = validator.validate(patient=payload.patient, treatment=payload.treatment)
    return result.model_dump()


@router.post("/analyze-documents")
def analyze_documents(
    role: str = Form(...),
    medical_history: UploadFile = File(...),
    treatment_plan: UploadFile = File(...),
) -> dict:
    normalized_role = role.strip().lower()
    if normalized_role not in {"doctor", "patient"}:
        raise HTTPException(status_code=400, detail="role должен быть 'doctor' или 'patient'.")

    history_text = _extract_text_from_upload(medical_history)
    treatment_text = _extract_text_from_upload(treatment_plan)

    patient = _build_patient_case(history_text)
    treatment = _build_treatment_plan(treatment_text, patient.patient_id)
    result = validator.validate(patient=patient, treatment=treatment)

    fallback_message = (
        result.detailed_analysis_doctor if normalized_role == "doctor" else result.patient_explanation
    )

    role_message = fallback_message
    try:
        generated_message = openrouter_client.generate_role_message(
            role=normalized_role,
            patient_text=history_text,
            treatment_text=treatment_text,
            verification=result,
        )
        if generated_message:
            role_message = generated_message
    except Exception:
        role_message = fallback_message

    return {
        "role": normalized_role,
        "analysis": result.model_dump(),
        "message_for_role": role_message,
        "allow_follow_up_questions": False,
    }


@router.post("/clinical-assistant")
def clinical_assistant(
    role: str = Form(...),
    request_type: str = Form(...),
    medical_history: UploadFile = File(...),
    latest_treatment: UploadFile | None = File(None),
) -> dict:
    normalized_role = role.strip().lower()
    if normalized_role not in {"doctor", "patient"}:
        raise HTTPException(status_code=400, detail="role должен быть 'doctor' или 'patient'.")

    normalized_request_type = request_type.strip().lower()
    if normalized_request_type not in {"next_steps", "treatment_review"}:
        raise HTTPException(status_code=400, detail="request_type должен быть 'next_steps' или 'treatment_review'.")

    history_text = _extract_text_from_upload(medical_history)
    latest_treatment_text = _extract_text_from_upload(latest_treatment) if latest_treatment else None

    if normalized_request_type == "treatment_review" and not latest_treatment_text:
        raise HTTPException(status_code=400, detail="Для treatment_review требуется файл latest_treatment.")

    guidelines_context, guideline_sources = _build_guidelines_context_and_sources(
        history_text=history_text,
        latest_treatment_text=latest_treatment_text,
    )

    verification_result = None
    if latest_treatment_text:
        patient = _build_patient_case(history_text)
        treatment = _build_treatment_plan(latest_treatment_text, patient.patient_id)
        verification_result = validator.validate(patient=patient, treatment=treatment)

    guidelines_context_found = bool(guidelines_context.strip())
    if not guidelines_context_found:
        return {
            "role": normalized_role,
            "request_type": normalized_request_type,
            "response_text": _guideline_context_required_message(
                role=normalized_role,
                request_type=normalized_request_type,
            ),
            "guidelines_context_found": False,
            "guideline_sources": [],
            "verification": verification_result.model_dump() if verification_result else None,
            "allow_follow_up_questions": False,
        }

    role_message = None
    try:
        role_message = openrouter_client.generate_clinical_response(
            role=normalized_role,
            request_type=normalized_request_type,
            history_text=history_text,
            guidelines_context=guidelines_context,
            latest_treatment_text=latest_treatment_text,
            verification=verification_result,
        )
    except Exception:
        role_message = None

    if not role_message:
        role_message = _fallback_clinical_message(
            role=normalized_role,
            request_type=normalized_request_type,
            verification_result=verification_result,
        )

    return {
        "role": normalized_role,
        "request_type": normalized_request_type,
        "response_text": role_message,
        "guidelines_context_found": guidelines_context_found,
        "guideline_sources": guideline_sources,
        "verification": verification_result.model_dump() if verification_result else None,
        "allow_follow_up_questions": False,
    }
