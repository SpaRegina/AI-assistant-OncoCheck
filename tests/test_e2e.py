from datetime import date

from fastapi.testclient import TestClient

from src.api.main import app


def test_e2e_verify_treatment_flow() -> None:
    payload = {
        "patient": {
            "patient_id": "E2E001",
            "diagnosis": "Рак молочной железы",
            "stage": "IIA",
            "performance_status": "1",
            "molecular_markers": {"HER2": "negative"},
            "comorbidities": ["гипертония"],
            "prior_treatments": [],
        },
        "treatment": {
            "plan_id": "E2EPLAN001",
            "patient_id": "E2E001",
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
            "rationale": "Адъювантная терапия",
        },
    }

    client = TestClient(app)
    response = client.post("/api/v1/verify-treatment", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body["patient_id"] == "E2E001"
    assert body["plan_id"] == "E2EPLAN001"
    assert "compliance_status" in body
    assert "overall_summary" in body
