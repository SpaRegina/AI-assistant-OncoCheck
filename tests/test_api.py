from datetime import date

from fastapi.testclient import TestClient

from src.api.main import app
from src.models.response import ComplianceStatus, VerificationResult


class _FakeValidator:
    def validate(self, patient, treatment):
        return VerificationResult(
            patient_id=patient.patient_id,
            plan_id=treatment.plan_id,
            compliance_status=ComplianceStatus.COMPLIANT,
            overall_summary="ok",
            detailed_analysis_doctor="ok",
            patient_explanation="ok",
            confidence_level=0.9,
        )


class _FakeOpenRouterClient:
    def generate_clinical_response(
        self,
        role,
        request_type,
        history_text,
        guidelines_context,
        latest_treatment_text=None,
        verification=None,
    ):
        return f"mocked-{role}-{request_type}"


class _FakeRetriever:
    def retrieve(self, query, filters=None, top_k=5):
        return [{"text": "guideline context"}]


class _FakeOpenRouterRoleMessageClient:
    def generate_role_message(self, role, patient_text, treatment_text, verification):
        return None


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_frontend_index_page() -> None:
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Выберите роль" in response.text


def test_verify_treatment_endpoint(monkeypatch) -> None:
    import src.api.endpoints as endpoints

    monkeypatch.setattr(endpoints, "validator", _FakeValidator())

    payload = {
        "patient": {
            "patient_id": "PAT001",
            "diagnosis": "Рак молочной железы",
            "stage": "IIA",
            "performance_status": "1",
            "molecular_markers": {},
            "comorbidities": [],
            "prior_treatments": [],
        },
        "treatment": {
            "plan_id": "PLAN001",
            "patient_id": "PAT001",
            "lines": [
                {
                    "line_number": 1,
                    "regimen_name": "AC",
                    "drugs": [
                        {
                            "drug_name": "Доксорубицин",
                            "dose": 60,
                            "unit": "мг/м2",
                            "route": "в/в",
                            "frequency": "день 1",
                        }
                    ],
                    "cycle_length_days": 21,
                    "number_of_cycles": 4,
                }
            ],
            "start_date": str(date.today()),
            "rationale": None,
        },
    }

    client = TestClient(app)
    response = client.post("/api/v1/verify-treatment", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["patient_id"] == "PAT001"
    assert body["plan_id"] == "PLAN001"
    assert body["compliance_status"] == "compliant"


def test_analyze_documents_endpoint_for_doctor(monkeypatch) -> None:
    import src.api.endpoints as endpoints

    monkeypatch.setattr(endpoints, "validator", _FakeValidator())
    monkeypatch.setattr(endpoints, "openrouter_client", _FakeOpenRouterRoleMessageClient())

    files = {
        "medical_history": ("history.txt", "Диагноз: Рак молочной железы. ECOG: 1"),
        "treatment_plan": ("plan.txt", "Схема: AC Доксорубицин 60 мг/м2"),
    }
    data = {"role": "doctor"}

    client = TestClient(app)
    response = client.post("/api/v1/analyze-documents", data=data, files=files)

    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "doctor"
    assert body["allow_follow_up_questions"] is False
    assert body["message_for_role"] == "ok"
    assert body["analysis"]["compliance_status"] == "compliant"


def test_analyze_documents_endpoint_rejects_invalid_role(monkeypatch) -> None:
    import src.api.endpoints as endpoints

    monkeypatch.setattr(endpoints, "validator", _FakeValidator())
    monkeypatch.setattr(endpoints, "openrouter_client", _FakeOpenRouterRoleMessageClient())

    files = {
        "medical_history": ("history.txt", "Диагноз: Рак молочной железы. ECOG: 1"),
        "treatment_plan": ("plan.txt", "Схема: AC Доксорубицин 60 мг/м2"),
    }
    data = {"role": "admin"}

    client = TestClient(app)
    response = client.post("/api/v1/analyze-documents", data=data, files=files)

    assert response.status_code == 400
    assert "role" in response.json()["detail"]


def test_clinical_assistant_next_steps(monkeypatch) -> None:
    import src.api.endpoints as endpoints

    monkeypatch.setattr(endpoints, "validator", _FakeValidator())
    monkeypatch.setattr(endpoints, "openrouter_client", _FakeOpenRouterClient())
    monkeypatch.setattr(endpoints, "guideline_retriever", _FakeRetriever())

    files = {
        "medical_history": ("history.txt", "Диагноз: Рак легкого. ECOG: 1"),
    }
    data = {"role": "doctor", "request_type": "next_steps"}

    client = TestClient(app)
    response = client.post("/api/v1/clinical-assistant", data=data, files=files)

    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "doctor"
    assert body["request_type"] == "next_steps"
    assert body["response_text"] == "mocked-doctor-next_steps"
    assert body["allow_follow_up_questions"] is False
    assert body["guidelines_context_found"] is True
    assert body["verification"] is None


def test_clinical_assistant_treatment_review_requires_latest_treatment(monkeypatch) -> None:
    import src.api.endpoints as endpoints

    monkeypatch.setattr(endpoints, "validator", _FakeValidator())
    monkeypatch.setattr(endpoints, "openrouter_client", _FakeOpenRouterClient())
    monkeypatch.setattr(endpoints, "guideline_retriever", _FakeRetriever())

    files = {
        "medical_history": ("history.txt", "Диагноз: Рак легкого. ECOG: 1"),
    }
    data = {"role": "doctor", "request_type": "treatment_review"}

    client = TestClient(app)
    response = client.post("/api/v1/clinical-assistant", data=data, files=files)

    assert response.status_code == 400
    assert "latest_treatment" in response.json()["detail"]


def test_clinical_assistant_treatment_review_with_latest_treatment(monkeypatch) -> None:
    import src.api.endpoints as endpoints

    monkeypatch.setattr(endpoints, "validator", _FakeValidator())
    monkeypatch.setattr(endpoints, "openrouter_client", _FakeOpenRouterClient())
    monkeypatch.setattr(endpoints, "guideline_retriever", _FakeRetriever())

    files = {
        "medical_history": ("history.txt", "Диагноз: Рак легкого. ECOG: 1"),
        "latest_treatment": ("latest.txt", "Пеметрексед 500 мг/м2"),
    }
    data = {"role": "patient", "request_type": "treatment_review"}

    client = TestClient(app)
    response = client.post("/api/v1/clinical-assistant", data=data, files=files)

    assert response.status_code == 200
    body = response.json()
    assert body["role"] == "patient"
    assert body["request_type"] == "treatment_review"
    assert body["response_text"] == "mocked-patient-treatment_review"
    assert body["verification"]["compliance_status"] == "compliant"
