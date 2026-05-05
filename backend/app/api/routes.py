from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.entities import Appointment, Consultation, Owner, Pet
from app.schemas.petcare import (
    AppointmentCreate,
    AppointmentRead,
    ConsultationCreate,
    ConsultationRead,
    OwnerCreate,
    OwnerRead,
    PetCreate,
    PetRead,
    TriageRequest,
    TriageResponse,
)
from app.services.triage import build_suggestion, build_summary, classify_risk, get_triage_agent

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/owners", response_model=OwnerRead, status_code=status.HTTP_201_CREATED)
def create_or_get_owner(payload: OwnerCreate, db: Session = Depends(get_db)) -> Owner:
    owner = db.scalar(select(Owner).where(Owner.phone == payload.phone))
    if owner:
        owner.name = payload.name
    else:
        owner = Owner(name=payload.name, phone=payload.phone)
        db.add(owner)
    db.commit()
    db.refresh(owner)
    return owner


@router.post("/pets", response_model=PetRead, status_code=status.HTTP_201_CREATED)
def create_pet(payload: PetCreate, db: Session = Depends(get_db)) -> Pet:
    owner = db.get(Owner, payload.owner_id)
    if not owner:
        raise HTTPException(status_code=404, detail="Owner not found")
    pet = Pet(**payload.model_dump())
    db.add(pet)
    db.commit()
    db.refresh(pet)
    return pet


@router.get("/pets", response_model=list[PetRead])
def list_pets(db: Session = Depends(get_db)) -> list[Pet]:
    return list(db.scalars(select(Pet).order_by(Pet.created_at.desc())).all())


@router.get("/pets/{pet_id}", response_model=PetRead)
def get_pet(pet_id: int, db: Session = Depends(get_db)) -> Pet:
    pet = db.get(Pet, pet_id)
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    return pet


@router.post(
    "/consultations",
    response_model=ConsultationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_consultation(
    payload: ConsultationCreate,
    db: Session = Depends(get_db),
) -> Consultation:
    pet = db.get(Pet, payload.pet_id)
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")

    risk_level = payload.risk_level or classify_risk(payload.main_symptom)
    summary = payload.summary or build_summary(payload)
    suggestion = payload.suggestion or build_suggestion(risk_level)
    consultation = Consultation(
        **payload.model_dump(exclude={"risk_level", "summary", "suggestion", "source"}),
        risk_level=risk_level,
        summary=summary,
        suggestion=suggestion,
        source=payload.source,
    )
    db.add(consultation)
    db.commit()
    db.refresh(consultation)
    return consultation


@router.get("/consultations", response_model=list[ConsultationRead])
def list_consultations(
    pet_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[Consultation]:
    statement = select(Consultation).order_by(Consultation.created_at.desc())
    if pet_id is not None:
        statement = statement.where(Consultation.pet_id == pet_id)
    return list(db.scalars(statement).all())


@router.post(
    "/appointments",
    response_model=AppointmentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
) -> Appointment:
    if not db.get(Owner, payload.owner_id):
        raise HTTPException(status_code=404, detail="Owner not found")
    pet = db.get(Pet, payload.pet_id)
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")
    if pet.owner_id != payload.owner_id:
        raise HTTPException(status_code=400, detail="Pet does not belong to owner")
    if payload.consultation_id:
        consultation = db.get(Consultation, payload.consultation_id)
        if not consultation:
            raise HTTPException(status_code=404, detail="Consultation not found")
        if consultation.pet_id != payload.pet_id:
            raise HTTPException(status_code=400, detail="Consultation does not belong to pet")

    appointment = Appointment(**payload.model_dump())
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    return appointment


@router.get("/appointments", response_model=list[AppointmentRead])
def list_appointments(db: Session = Depends(get_db)) -> list[Appointment]:
    return list(db.scalars(select(Appointment).order_by(Appointment.created_at.desc())).all())


@router.post("/agent/triage", response_model=TriageResponse)
def triage_agent(
    payload: TriageRequest,
    settings: Settings = Depends(get_settings),
) -> TriageResponse:
    try:
        agent = get_triage_agent(
            provider=settings.agent_provider,
            dify_api_base_url=settings.dify_api_base_url,
            dify_api_key=settings.dify_api_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return agent.triage(payload)
