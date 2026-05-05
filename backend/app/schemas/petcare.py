from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class OwnerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    phone: str = Field(min_length=5, max_length=30)


class OwnerRead(OwnerCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PetCreate(BaseModel):
    owner_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=80)
    species: str = Field(min_length=1, max_length=40)
    breed: Optional[str] = None
    age: Optional[str] = None
    gender: Optional[str] = None
    weight_kg: Optional[float] = Field(default=None, ge=0)


class PetRead(PetCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConsultationCreate(BaseModel):
    pet_id: int = Field(gt=0)
    main_symptom: str = Field(min_length=1)
    duration: Optional[str] = None
    mental_status: Optional[str] = None
    appetite: Optional[str] = None
    excretion: Optional[str] = None
    vomiting: Optional[str] = None
    medical_history: Optional[str] = None
    risk_level: Optional[str] = None
    summary: Optional[str] = None
    suggestion: Optional[str] = None
    source: str = "rule_based"


class ConsultationRead(BaseModel):
    id: int
    pet_id: int
    main_symptom: str
    duration: Optional[str]
    mental_status: Optional[str]
    appetite: Optional[str]
    excretion: Optional[str]
    vomiting: Optional[str]
    medical_history: Optional[str]
    risk_level: str
    summary: str
    suggestion: str
    source: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AppointmentCreate(BaseModel):
    owner_id: int = Field(gt=0)
    pet_id: int = Field(gt=0)
    consultation_id: Optional[int] = Field(default=None, gt=0)
    appointment_time: datetime
    remark: Optional[str] = None


class AppointmentRead(AppointmentCreate):
    id: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TriageRequest(BaseModel):
    text: str = Field(min_length=1)
    pet_name: Optional[str] = None
    species: Optional[str] = None
    breed: Optional[str] = None
    age: Optional[str] = None
    gender: Optional[str] = None
    weight_kg: Optional[float] = None
    duration: Optional[str] = None
    mental_status: Optional[str] = None
    appetite: Optional[str] = None
    excretion: Optional[str] = None
    vomiting: Optional[str] = None
    medical_history: Optional[str] = None


class TriageResponse(BaseModel):
    risk_level: str
    missing_fields: list[str]
    summary: str
    suggestion: str
    safety_notice: str
    source: str = "rule_based"
