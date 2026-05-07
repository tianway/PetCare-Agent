from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.security import create_access_token, verify_password
from app.models.entities import (
    AdminUser,
    Appointment,
    AuditLog,
    Consultation,
    Doctor,
    Owner,
    Pet,
    SalePet,
    ServicePrice,
)
from app.schemas.petcare import (
    AppointmentCreate,
    AppointmentOptionsRead,
    AppointmentRead,
    AppointmentSlotRead,
    AppointmentUpdate,
    AuditLogRead,
    ChatRequest,
    ChatResponse,
    ConsultationCreate,
    ConsultationRead,
    CurrentUser,
    DoctorCreate,
    DoctorRead,
    DoctorUpdate,
    LoginRequest,
    LoginResponse,
    OwnerCreate,
    OwnerRead,
    PetCreate,
    PetRead,
    SalePetCreate,
    SalePetRead,
    SalePetUpdate,
    ServicePriceCreate,
    ServicePriceRead,
    ServicePriceUpdate,
    StatisticsResponse,
    TriageRequest,
    TriageResponse,
)
from app.services.chat import get_chat_agent
from app.services.triage import build_suggestion, build_summary, classify_risk, get_triage_agent

router = APIRouter(prefix="/api")

APPOINTMENT_SLOT_MINUTES = 30
APPOINTMENT_BUSINESS_START = time(hour=9)
APPOINTMENT_BUSINESS_END = time(hour=18)
ACTIVE_APPOINTMENT_STATUSES = {"pending", "confirmed"}


def parse_hhmm(value: str, fallback: time) -> time:
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError:
        return fallback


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
    if payload.doctor_id:
        doctor = db.get(Doctor, payload.doctor_id)
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found")
        if not doctor.is_active:
            raise HTTPException(status_code=400, detail="Doctor is inactive")
    else:
        doctor = None

    normalized_appointment_time = normalize_slot_time(payload.appointment_time)
    if not is_appointment_time_in_schedule(normalized_appointment_time, doctor):
        raise HTTPException(status_code=400, detail="Appointment time is outside working hours")

    if is_appointment_time_taken(normalized_appointment_time, db, payload.doctor_id):
        raise HTTPException(status_code=409, detail="Appointment time is not available")

    appointment_data = payload.model_dump()
    appointment_data["appointment_time"] = normalized_appointment_time
    appointment = Appointment(**appointment_data)
    db.add(appointment)
    db.commit()
    db.refresh(appointment)
    return appointment


def normalize_slot_time(value: datetime) -> datetime:
    if value.tzinfo is not None:
        value = value.astimezone().replace(tzinfo=None)
    return value.replace(second=0, microsecond=0)


def is_appointment_time_taken(
    appointment_time: datetime,
    db: Session,
    doctor_id: int | None = None,
) -> bool:
    normalized_time = normalize_slot_time(appointment_time)
    if doctor_id is not None:
        return not has_doctor_capacity(normalized_time, db, doctor_id)
    return not has_general_appointment_capacity(normalized_time, db)


def list_active_doctors(db: Session) -> list[Doctor]:
    return list(
        db.scalars(
            select(Doctor)
            .where(Doctor.is_active.is_(True))
            .order_by(Doctor.id.asc())
        ).all()
    )


def is_doctor_working_at(doctor: Doctor, appointment_time: datetime) -> bool:
    appointment_clock = appointment_time.time()
    start = parse_hhmm(doctor.work_start, APPOINTMENT_BUSINESS_START)
    end = parse_hhmm(doctor.work_end, APPOINTMENT_BUSINESS_END)
    return start <= appointment_clock < end


def list_working_doctors(
    appointment_time: datetime,
    db: Session,
) -> list[Doctor]:
    return [
        doctor
        for doctor in list_active_doctors(db)
        if is_doctor_working_at(doctor, appointment_time)
    ]


def count_active_appointments_at(
    appointment_time: datetime,
    db: Session,
    doctor_ids: list[int] | None = None,
) -> int:
    statement = select(func.count()).select_from(Appointment).where(
        Appointment.appointment_time == appointment_time,
        Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
    )
    if doctor_ids is not None:
        statement = statement.where(
            or_(
                Appointment.doctor_id.is_(None),
                Appointment.doctor_id.in_(doctor_ids),
            )
        )
    return db.scalar(statement) or 0


def has_general_appointment_capacity(
    appointment_time: datetime,
    db: Session,
) -> bool:
    active_doctors = list_active_doctors(db)
    if not active_doctors:
        return (
            is_appointment_time_in_schedule(appointment_time)
            and count_active_appointments_at(appointment_time, db, []) == 0
        )

    working_doctors = [
        doctor
        for doctor in active_doctors
        if is_doctor_working_at(doctor, appointment_time)
    ]
    if not working_doctors:
        return False
    booked_count = count_active_appointments_at(
        appointment_time,
        db,
        [doctor.id for doctor in working_doctors],
    )
    return booked_count < len(working_doctors)


def has_doctor_capacity(
    appointment_time: datetime,
    db: Session,
    doctor_id: int,
) -> bool:
    doctor = db.get(Doctor, doctor_id)
    if not doctor or not doctor.is_active or not is_doctor_working_at(doctor, appointment_time):
        return False

    direct_booking = db.scalar(
        select(Appointment).where(
            Appointment.appointment_time == appointment_time,
            Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES),
            Appointment.doctor_id == doctor_id,
        )
    )
    if direct_booking is not None:
        return False

    working_doctors = list_working_doctors(appointment_time, db)
    booked_count = count_active_appointments_at(
        appointment_time,
        db,
        [doctor.id for doctor in working_doctors],
    )
    return booked_count < len(working_doctors)


def is_appointment_time_in_schedule(
    appointment_time: datetime,
    doctor: Doctor | None = None,
) -> bool:
    if doctor is None:
        start = APPOINTMENT_BUSINESS_START
        end = APPOINTMENT_BUSINESS_END
    else:
        start = parse_hhmm(doctor.work_start, APPOINTMENT_BUSINESS_START)
        end = parse_hhmm(doctor.work_end, APPOINTMENT_BUSINESS_END)
    appointment_clock = appointment_time.time()
    return start <= appointment_clock < end


def build_appointment_slots(
    target_date: date,
    db: Session,
    doctor_id: int | None = None,
) -> list[AppointmentSlotRead]:
    doctor: Doctor | None = None
    if doctor_id is not None:
        doctor = db.get(Doctor, doctor_id)
        if not doctor:
            raise HTTPException(status_code=404, detail="Doctor not found")
        if not doctor.is_active:
            raise HTTPException(status_code=400, detail="Doctor is inactive")

    slots: list[AppointmentSlotRead] = []
    schedule_start = (
        parse_hhmm(doctor.work_start, APPOINTMENT_BUSINESS_START)
        if doctor
        else APPOINTMENT_BUSINESS_START
    )
    schedule_end = (
        parse_hhmm(doctor.work_end, APPOINTMENT_BUSINESS_END)
        if doctor
        else APPOINTMENT_BUSINESS_END
    )
    current = datetime.combine(target_date, schedule_start)
    end = datetime.combine(target_date, schedule_end)
    while current < end:
        has_capacity = (
            has_doctor_capacity(current, db, doctor_id)
            if doctor_id is not None
            else has_general_appointment_capacity(current, db)
        )
        if has_capacity:
            slots.append(
                AppointmentSlotRead(
                    appointment_time=current,
                    doctor_id=doctor_id,
                    available=True,
                )
            )
        current += timedelta(minutes=APPOINTMENT_SLOT_MINUTES)
    return slots


@router.get("/appointment-slots", response_model=list[AppointmentSlotRead])
def list_appointment_slots(
    appointment_date: date | None = Query(default=None, alias="date"),
    doctor_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[AppointmentSlotRead]:
    target_date = appointment_date or (datetime.now() + timedelta(days=1)).date()
    return build_appointment_slots(target_date, db, doctor_id)


@router.get("/appointment-options", response_model=AppointmentOptionsRead)
def list_appointment_options(
    owner_name: str | None = None,
    owner_phone: str | None = None,
    pet_name: str | None = None,
    db: Session = Depends(get_db),
) -> AppointmentOptionsRead:
    owner_name = owner_name.strip() if owner_name else None
    owner_phone = owner_phone.strip() if owner_phone else None
    pet_name = pet_name.strip() if pet_name else None

    owners: list[Owner] = []
    pets: list[Pet] = []
    has_owner_filter = bool(owner_name or owner_phone)
    if has_owner_filter:
        owner_statement = select(Owner).order_by(Owner.created_at.desc())
        if owner_name:
            owner_statement = owner_statement.where(Owner.name.contains(owner_name))
        if owner_phone:
            owner_statement = owner_statement.where(Owner.phone.contains(owner_phone))
        owners = list(db.scalars(owner_statement.limit(10)).all())

        if owners:
            pet_statement = (
                select(Pet)
                .where(Pet.owner_id.in_([owner.id for owner in owners]))
                .order_by(Pet.created_at.desc())
            )
            if pet_name:
                pet_statement = pet_statement.where(Pet.name.contains(pet_name))
            pets = list(db.scalars(pet_statement.limit(10)).all())

    doctors = list(
        db.scalars(
            select(Doctor)
            .where(Doctor.is_active.is_(True))
            .order_by(Doctor.id.asc())
            .limit(20)
        ).all()
    )
    return AppointmentOptionsRead(owners=owners, pets=pets, doctors=doctors)


@router.get("/appointments", response_model=list[AppointmentRead])
def list_appointments(db: Session = Depends(get_db)) -> list[Appointment]:
    return list(db.scalars(select(Appointment).order_by(Appointment.created_at.desc())).all())


@router.put("/admin/appointments/{appointment_id}", response_model=AppointmentRead)
def admin_update_appointment(
    appointment_id: int,
    payload: AppointmentUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin", "reception", "doctor")),
) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(appointment, field, value)
    db.commit()
    db.refresh(appointment)
    return appointment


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


@router.post("/agent/chat", response_model=ChatResponse)
def agent_chat(
    payload: ChatRequest,
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    """Multi-turn conversational endpoint.

    Forwards user message + conversation_id to Dify chat-messages. Falls back
    to direct RagFlow retrieval (no LLM) when Dify is unreachable, or to a
    safety-only message when both are down.
    """
    try:
        agent = get_chat_agent(
            provider=settings.agent_provider,
            dify_api_base_url=settings.dify_api_base_url,
            dify_api_key=settings.effective_dify_chat_api_key,
            ragflow_api_base_url=settings.ragflow_api_base_url,
            ragflow_api_key=settings.ragflow_api_key,
            ragflow_dataset_ids=settings.ragflow_dataset_id_list,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return agent.chat(payload)


# ---------------------------------------------------------------------------
# Doctor / ServicePrice / SalePet — public read + admin write
# ---------------------------------------------------------------------------


@router.get("/doctors", response_model=list[DoctorRead])
def list_doctors(
    active_only: bool = True,
    db: Session = Depends(get_db),
) -> list[Doctor]:
    statement = select(Doctor).order_by(Doctor.id.asc())
    if active_only:
        statement = statement.where(Doctor.is_active.is_(True))
    return list(db.scalars(statement).all())


@router.get("/doctors/{doctor_id}", response_model=DoctorRead)
def get_doctor(doctor_id: int, db: Session = Depends(get_db)) -> Doctor:
    doctor = db.get(Doctor, doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor


@router.get("/service-prices", response_model=list[ServicePriceRead])
def list_service_prices(
    category: Optional[str] = None,
    active_only: bool = True,
    db: Session = Depends(get_db),
) -> list[ServicePrice]:
    statement = select(ServicePrice).order_by(ServicePrice.category.asc(), ServicePrice.id.asc())
    if active_only:
        statement = statement.where(ServicePrice.is_active.is_(True))
    if category:
        statement = statement.where(ServicePrice.category == category)
    return list(db.scalars(statement).all())


@router.get("/sale-pets", response_model=list[SalePetRead])
def list_sale_pets(
    species: Optional[str] = None,
    available_only: bool = True,
    db: Session = Depends(get_db),
) -> list[SalePet]:
    statement = select(SalePet).order_by(SalePet.created_at.desc())
    if available_only:
        statement = statement.where(SalePet.status == "available")
    if species:
        statement = statement.where(SalePet.species == species)
    return list(db.scalars(statement).all())


@router.post(
    "/admin/doctors",
    response_model=DoctorRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_doctor(
    payload: DoctorCreate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> Doctor:
    doctor = Doctor(**payload.model_dump())
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    return doctor


@router.put("/admin/doctors/{doctor_id}", response_model=DoctorRead)
def admin_update_doctor(
    doctor_id: int,
    payload: DoctorUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> Doctor:
    doctor = db.get(Doctor, doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(doctor, field, value)
    db.commit()
    db.refresh(doctor)
    return doctor


@router.post(
    "/admin/service-prices",
    response_model=ServicePriceRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_service_price(
    payload: ServicePriceCreate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> ServicePrice:
    price = ServicePrice(**payload.model_dump())
    db.add(price)
    db.commit()
    db.refresh(price)
    return price


@router.put("/admin/service-prices/{price_id}", response_model=ServicePriceRead)
def admin_update_service_price(
    price_id: int,
    payload: ServicePriceUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> ServicePrice:
    price = db.get(ServicePrice, price_id)
    if not price:
        raise HTTPException(status_code=404, detail="Service price not found")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(price, field, value)
    db.commit()
    db.refresh(price)
    return price


@router.post(
    "/admin/sale-pets",
    response_model=SalePetRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_sale_pet(
    payload: SalePetCreate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> SalePet:
    sale_pet = SalePet(**payload.model_dump())
    db.add(sale_pet)
    db.commit()
    db.refresh(sale_pet)
    return sale_pet


@router.put("/admin/sale-pets/{sale_pet_id}", response_model=SalePetRead)
def admin_update_sale_pet(
    sale_pet_id: int,
    payload: SalePetUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> SalePet:
    sale_pet = db.get(SalePet, sale_pet_id)
    if not sale_pet:
        raise HTTPException(status_code=404, detail="Sale pet not found")
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(sale_pet, field, value)
    db.commit()
    db.refresh(sale_pet)
    return sale_pet


@router.get("/admin/statistics", response_model=StatisticsResponse)
def admin_statistics(
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> StatisticsResponse:
    today_start = datetime.combine(datetime.now().date(), time.min)

    total_owners = db.scalar(select(func.count()).select_from(Owner)) or 0
    total_pets = db.scalar(select(func.count()).select_from(Pet)) or 0
    total_consultations = db.scalar(select(func.count()).select_from(Consultation)) or 0
    consultations_today = (
        db.scalar(
            select(func.count())
            .select_from(Consultation)
            .where(Consultation.created_at >= today_start)
        )
        or 0
    )

    risk_rows = db.execute(
        select(Consultation.risk_level, func.count())
        .group_by(Consultation.risk_level)
    ).all()
    consultations_by_risk = {risk: count for risk, count in risk_rows}

    source_rows = db.execute(
        select(Consultation.source, func.count())
        .group_by(Consultation.source)
    ).all()
    consultations_by_source = {source: count for source, count in source_rows}

    total_appointments = db.scalar(select(func.count()).select_from(Appointment)) or 0
    pending_appointments = (
        db.scalar(
            select(func.count())
            .select_from(Appointment)
            .where(Appointment.status == "pending")
        )
        or 0
    )

    total_doctors = (
        db.scalar(select(func.count()).select_from(Doctor).where(Doctor.is_active.is_(True))) or 0
    )
    total_service_items = (
        db.scalar(
            select(func.count()).select_from(ServicePrice).where(ServicePrice.is_active.is_(True))
        )
        or 0
    )
    total_sale_pets_available = (
        db.scalar(
            select(func.count()).select_from(SalePet).where(SalePet.status == "available")
        )
        or 0
    )

    return StatisticsResponse(
        total_owners=total_owners,
        total_pets=total_pets,
        total_consultations=total_consultations,
        consultations_today=consultations_today,
        consultations_by_risk=consultations_by_risk,
        consultations_by_source=consultations_by_source,
        total_appointments=total_appointments,
        pending_appointments=pending_appointments,
        total_doctors=total_doctors,
        total_service_items=total_service_items,
        total_sale_pets_available=total_sale_pets_available,
    )


@router.get("/admin/audit-logs", response_model=list[AuditLogRead])
def list_audit_logs(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_roles("admin")),
) -> list[AuditLog]:
    if limit > 200:
        limit = 200
    if limit < 1:
        limit = 1
    if offset < 0:
        offset = 0
    statement = (
        select(AuditLog)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(statement).all())


@router.post("/auth/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    user = db.query(AdminUser).filter(AdminUser.username == payload.username).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    token = create_access_token(sub=user.username, role=user.role)
    return LoginResponse(
        access_token=token,
        user=CurrentUser.model_validate(user),
    )


@router.get("/auth/me", response_model=CurrentUser)
def read_me(current: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    return current
