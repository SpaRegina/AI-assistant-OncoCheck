"""Patient models."""

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class PerformanceStatus(str, Enum):
    ECOG_0 = "0"
    ECOG_1 = "1"
    ECOG_2 = "2"
    ECOG_3 = "3"
    ECOG_4 = "4"


class PatientCase(BaseModel):
    patient_id: str = Field(..., description="De-identified patient ID")
    diagnosis: str = Field(..., description="Diagnosis")
    icd10_code: Optional[str] = Field(None, description="ICD-10 code")
    stage: str = Field(..., description="Disease stage")
    histology: Optional[str] = Field(None, description="Histology")
    molecular_markers: Dict[str, str] = Field(default_factory=dict)
    comorbidities: List[str] = Field(default_factory=list)
    performance_status: PerformanceStatus = Field(...)
    prior_treatments: List[str] = Field(default_factory=list)
