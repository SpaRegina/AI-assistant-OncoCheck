"""Treatment plan models."""

from datetime import date
from typing import List, Optional

from pydantic import BaseModel


class DrugDose(BaseModel):
    drug_name: str
    dose: float
    unit: str
    route: str
    frequency: str


class TreatmentLine(BaseModel):
    line_number: int
    regimen_name: str
    drugs: List[DrugDose]
    cycle_length_days: int
    number_of_cycles: int


class TreatmentPlan(BaseModel):
    plan_id: str
    patient_id: str
    lines: List[TreatmentLine]
    start_date: date
    rationale: Optional[str] = None
