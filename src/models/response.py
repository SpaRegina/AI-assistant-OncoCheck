"""Verification response models."""

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class ComplianceStatus(str, Enum):
    COMPLIANT = "compliant"
    PARTIAL = "partial_compliance"
    NON_COMPLIANT = "non_compliant"
    INSUFFICIENT_DATA = "insufficient_data"


class GuidelineReference(BaseModel):
    source: str
    document_name: str
    section: Optional[str] = None
    quote: str


class VerificationIssue(BaseModel):
    severity: str
    category: str
    description: str
    recommendation: str
    references: List[GuidelineReference]


class VerificationResult(BaseModel):
    patient_id: str
    plan_id: str
    compliance_status: ComplianceStatus
    overall_summary: str
    issues: List[VerificationIssue] = Field(default_factory=list)
    detailed_analysis_doctor: str
    alternative_regimens: List[str] = Field(default_factory=list)
    patient_explanation: str
    confidence_level: float
