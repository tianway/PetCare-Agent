from datetime import datetime
from typing import Literal, Optional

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
    doctor_id: Optional[int] = Field(default=None, gt=0)
    consultation_id: Optional[int] = Field(default=None, gt=0)
    appointment_time: datetime
    remark: Optional[str] = None


class AppointmentRead(AppointmentCreate):
    id: int
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AppointmentSlotRead(BaseModel):
    appointment_time: datetime
    doctor_id: Optional[int] = None
    available: bool = True


class AppointmentUpdate(BaseModel):
    status: Optional[Literal["pending", "confirmed", "completed", "cancelled"]] = None
    appointment_time: Optional[datetime] = None
    remark: Optional[str] = None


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


class DoctorBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    title: Optional[str] = Field(default=None, max_length=80)
    specialty: Optional[str] = Field(default=None, max_length=120)
    years_of_experience: Optional[int] = Field(default=None, ge=0, le=80)
    bio: Optional[str] = None
    phone: Optional[str] = Field(default=None, max_length=30)
    avatar_url: Optional[str] = Field(default=None, max_length=255)
    work_start: str = Field(default="09:00", pattern=r"^\d{2}:\d{2}$")
    work_end: str = Field(default="18:00", pattern=r"^\d{2}:\d{2}$")
    is_active: bool = True


class DoctorCreate(DoctorBase):
    pass


class DoctorUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    title: Optional[str] = Field(default=None, max_length=80)
    specialty: Optional[str] = Field(default=None, max_length=120)
    years_of_experience: Optional[int] = Field(default=None, ge=0, le=80)
    bio: Optional[str] = None
    phone: Optional[str] = Field(default=None, max_length=30)
    avatar_url: Optional[str] = Field(default=None, max_length=255)
    work_start: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    work_end: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    is_active: Optional[bool] = None


class DoctorRead(DoctorBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AppointmentOptionsRead(BaseModel):
    owners: list[OwnerRead] = Field(default_factory=list)
    pets: list[PetRead] = Field(default_factory=list)
    doctors: list[DoctorRead] = Field(default_factory=list)


class ServicePriceBase(BaseModel):
    category: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = None
    price: float = Field(ge=0)
    unit: Optional[str] = Field(default=None, max_length=20)
    is_active: bool = True


class ServicePriceCreate(ServicePriceBase):
    pass


class ServicePriceUpdate(BaseModel):
    category: Optional[str] = Field(default=None, min_length=1, max_length=40)
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = None
    price: Optional[float] = Field(default=None, ge=0)
    unit: Optional[str] = Field(default=None, max_length=20)
    is_active: Optional[bool] = None


class ServicePriceRead(ServicePriceBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SalePetBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    species: str = Field(min_length=1, max_length=40)
    breed: Optional[str] = Field(default=None, max_length=80)
    age: Optional[str] = Field(default=None, max_length=40)
    gender: Optional[str] = Field(default=None, max_length=20)
    color: Optional[str] = Field(default=None, max_length=40)
    price: float = Field(ge=0)
    description: Optional[str] = None
    photo_url: Optional[str] = Field(default=None, max_length=255)
    status: str = Field(default="available", max_length=20)


class SalePetCreate(SalePetBase):
    pass


class SalePetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    species: Optional[str] = Field(default=None, min_length=1, max_length=40)
    breed: Optional[str] = Field(default=None, max_length=80)
    age: Optional[str] = Field(default=None, max_length=40)
    gender: Optional[str] = Field(default=None, max_length=20)
    color: Optional[str] = Field(default=None, max_length=40)
    price: Optional[float] = Field(default=None, ge=0)
    description: Optional[str] = None
    photo_url: Optional[str] = Field(default=None, max_length=255)
    status: Optional[str] = Field(default=None, max_length=20)


class SalePetRead(SalePetBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    conversation_id: Optional[str] = None
    intent_hint: Optional[str] = Field(
        default=None,
        description="Optional caller-side hint: triage / knowledge / profile / price / sale_pet / appointment",
    )
    pet_id: Optional[int] = Field(default=None, gt=0)
    owner_id: Optional[int] = Field(default=None, gt=0)


class ChatCitation(BaseModel):
    document_name: Optional[str] = None
    chunk_text: Optional[str] = None
    score: Optional[float] = None


class ChatResponse(BaseModel):
    reply: str
    conversation_id: Optional[str] = None
    intent: Optional[str] = None
    source: str
    safety_notice: str = ""
    citations: list[ChatCitation] = Field(default_factory=list)
    structured: Optional[dict] = None


class StatisticsResponse(BaseModel):
    total_owners: int
    total_pets: int
    total_consultations: int
    consultations_today: int
    consultations_by_risk: dict[str, int]
    consultations_by_source: dict[str, int]
    total_appointments: int
    pending_appointments: int
    total_doctors: int
    total_service_items: int
    total_sale_pets_available: int


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=128)


class CurrentUser(BaseModel):
    id: int
    username: str
    role: str
    display_name: Optional[str] = None
    doctor_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: CurrentUser


class AuditLogRead(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    role: Optional[str] = None
    method: str
    path: str
    status_code: int
    ip: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
