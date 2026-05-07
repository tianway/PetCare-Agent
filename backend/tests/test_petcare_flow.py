from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

from fastapi import HTTPException
import httpx
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from app.api.routes import (
    create_appointment,
    create_consultation,
    create_or_get_owner,
    create_pet,
    list_appointment_options,
    list_appointment_slots,
    list_appointments,
    list_consultations,
    list_pets,
    triage_agent,
)
from app.core.config import Settings
from app.core.database import Base
from app.models import entities  # noqa: F401
from app.models.entities import Doctor
from app.schemas.petcare import (
    AppointmentCreate,
    ConsultationCreate,
    OwnerCreate,
    PetCreate,
    TriageRequest,
)
from app.services.triage import DifyTriageAgent, classify_risk, get_triage_agent, triage
from scripts.check_demo_readiness import (
    CHINESE_RISK_LEVELS,
    CheckResult,
    build_demo_request,
    print_result,
)


def future_business_time(days: int = 1, hour: int = 10) -> datetime:
    return (datetime.now() + timedelta(days=days)).replace(
        hour=hour,
        minute=0,
        second=0,
        microsecond=0,
    )


class PetCareFlowTest(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()

    def tearDown(self) -> None:
        self.session.close()

    def test_triage_keeps_negated_high_risk_as_medium(self) -> None:
        self.assertEqual(classify_risk("猫咪腹泻 3 天，没有便血"), "中风险")

    def test_triage_agent_matches_legacy_function(self) -> None:
        request = TriageRequest(
            text="猫咪腹泻 3 天，食欲下降。",
            pet_name="雪球",
            species="猫",
            duration="3天",
            mental_status="精神较差",
            appetite="食欲下降",
            excretion="腹泻",
        )

        self.assertEqual(get_triage_agent().triage(request), triage(request))

    def test_demo_readiness_request_and_result_output(self) -> None:
        request = build_demo_request()

        self.assertEqual(request.pet_name, "雪球")
        self.assertIn(triage(request).risk_level, CHINESE_RISK_LEVELS)

        with patch("builtins.print") as mocked_print:
            print_result(CheckResult("triage_source", True, "source=dify"))

        mocked_print.assert_called_once_with("[PASS] triage_source: source=dify")

    def test_dify_triage_agent_falls_back_to_rule_based_agent(self) -> None:
        request = TriageRequest(
            text="猫咪腹泻 3 天，食欲下降。",
            pet_name="雪球",
            species="猫",
            duration="3天",
            mental_status="精神较差",
            appetite="食欲下降",
            excretion="腹泻",
        )
        agent = get_triage_agent("dify")

        self.assertIsInstance(agent, DifyTriageAgent)
        response = agent.triage(request)
        self.assertEqual(response.source, "dify_fallback")
        self.assertEqual(
            response.model_copy(update={"source": "rule_based"}),
            triage(request),
        )

    def test_dify_triage_agent_uses_workflow_response(self) -> None:
        request = TriageRequest(text="cat has low appetite", pet_name="Snow", species="cat")
        agent = DifyTriageAgent(
            api_base_url="https://api.dify.ai/v1/",
            api_key="test-key",
        )

        with patch("app.services.triage.httpx.post") as post:
            post.return_value = httpx.Response(
                200,
                request=httpx.Request("POST", "https://api.dify.ai/v1/workflows/run"),
                json={
                    "data": {
                        "outputs": {
                            "risk_level": "medium",
                            "missing_fields": ["duration"],
                            "summary": "Dify summary",
                            "suggestion": "Book a vet visit",
                            "safety_notice": "For triage only",
                        }
                    }
                },
            )

            response = agent.triage(request)

        post.assert_called_once()
        call = post.call_args
        self.assertEqual(call.args[0], "https://api.dify.ai/v1/workflows/run")
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(call.kwargs["json"]["response_mode"], "blocking")
        self.assertEqual(call.kwargs["json"]["inputs"]["pet_name"], "Snow")
        self.assertEqual(response.risk_level, "中风险")
        self.assertEqual(response.missing_fields, ["duration"])
        self.assertEqual(response.summary, "Dify summary")
        self.assertEqual(response.source, "dify")

    def test_dify_triage_agent_accepts_json_result_output(self) -> None:
        request = TriageRequest(text="dog cough", pet_name="Max", species="dog")
        agent = DifyTriageAgent(
            api_base_url="https://api.dify.ai/v1",
            api_key="test-key",
        )

        with patch("app.services.triage.httpx.post") as post:
            post.return_value = httpx.Response(
                200,
                request=httpx.Request("POST", "https://api.dify.ai/v1/workflows/run"),
                json={
                    "data": {
                        "outputs": {
                            "result": (
                                '{"risk_level":"low","missing_fields":[],'
                                '"summary":"Parsed summary",'
                                '"suggestion":"Keep monitoring"}'
                            )
                        }
                    }
                },
            )

            response = agent.triage(request)

        self.assertEqual(response.risk_level, "低风险")
        self.assertEqual(response.summary, "Parsed summary")
        self.assertEqual(response.source, "dify")

    def test_dify_triage_agent_falls_back_on_http_error(self) -> None:
        request = TriageRequest(
            text="cat has low appetite for 3 days",
            pet_name="Snow",
            species="cat",
            duration="3 days",
            mental_status="low",
            appetite="low",
            excretion="normal",
        )
        agent = DifyTriageAgent(
            api_base_url="https://api.dify.ai/v1",
            api_key="test-key",
        )

        with patch(
            "app.services.triage.httpx.post",
            side_effect=httpx.ConnectError("down"),
        ):
            response = agent.triage(request)

        self.assertEqual(response.source, "dify_fallback")
        self.assertEqual(
            response.model_copy(update={"source": "rule_based"}),
            triage(request),
        )

    def test_unknown_triage_agent_provider_is_rejected(self) -> None:
        with self.assertRaises(ValueError) as context:
            get_triage_agent("unknown")

        self.assertEqual(
            str(context.exception),
            "Unsupported triage agent provider: unknown",
        )

    def test_create_full_consultation_and_appointment_flow(self) -> None:
        triage = triage_agent(
            TriageRequest(
                text="猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
                pet_name="雪球",
                species="猫",
                breed="英短",
                age="2岁",
                gender="雌性",
                weight_kg=4.2,
                duration="3天",
                mental_status="精神较差",
                appetite="食欲下降",
                excretion="腹泻，无便血",
                vomiting="无呕吐",
                medical_history="暂无已知病史",
            ),
            settings=Settings(_env_file=None),
        )

        owner = create_or_get_owner(
            OwnerCreate(name="张女士", phone="13800000000"),
            db=self.session,
        )
        pet = create_pet(
            PetCreate(
                owner_id=owner.id,
                name="雪球",
                species="猫",
                breed="英短",
                age="2岁",
                gender="雌性",
                weight_kg=4.2,
            ),
            db=self.session,
        )
        consultation = create_consultation(
            ConsultationCreate(
                pet_id=pet.id,
                main_symptom="猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
                duration="3天",
                mental_status="精神较差",
                appetite="食欲下降",
                excretion="腹泻，无便血",
                vomiting="无呕吐",
                medical_history="暂无已知病史",
                risk_level=triage.risk_level,
                summary=triage.summary,
                suggestion=triage.suggestion,
                source=triage.source,
            ),
            db=self.session,
        )
        appointment = create_appointment(
            AppointmentCreate(
                owner_id=owner.id,
                pet_id=pet.id,
                consultation_id=consultation.id,
                appointment_time=future_business_time(),
                remark="预问诊后预约内科检查",
            ),
            db=self.session,
        )

        self.assertEqual(triage.risk_level, "中风险")
        self.assertEqual(consultation.source, "rule_based")
        self.assertIn("宠物名称：雪球", consultation.summary)
        self.assertEqual(appointment.status, "pending")
        self.assertEqual(len(list_pets(db=self.session)), 1)
        self.assertEqual(len(list_consultations(db=self.session)), 1)
        self.assertEqual(len(list_appointments(db=self.session)), 1)

    def test_create_consultation_persists_triage_source(self) -> None:
        owner = create_or_get_owner(
            OwnerCreate(name="张女士", phone="13800000000"),
            db=self.session,
        )
        pet = create_pet(
            PetCreate(owner_id=owner.id, name="雪球", species="猫"),
            db=self.session,
        )

        consultation = create_consultation(
            ConsultationCreate(
                pet_id=pet.id,
                main_symptom="猫咪腹泻 3 天",
                risk_level="中风险",
                summary="Dify summary",
                suggestion="Book a visit",
                source="dify",
            ),
            db=self.session,
        )

        self.assertEqual(consultation.source, "dify")
        self.assertEqual(list_consultations(db=self.session)[0].source, "dify")

    def test_create_appointment_rejects_pet_from_another_owner(self) -> None:
        owner = create_or_get_owner(
            OwnerCreate(name="张女士", phone="13800000000"),
            db=self.session,
        )
        other_owner = create_or_get_owner(
            OwnerCreate(name="李先生", phone="13900000000"),
            db=self.session,
        )
        pet = create_pet(
            PetCreate(owner_id=owner.id, name="雪球", species="猫"),
            db=self.session,
        )

        with self.assertRaises(HTTPException) as context:
            create_appointment(
                AppointmentCreate(
                    owner_id=other_owner.id,
                    pet_id=pet.id,
                    appointment_time=future_business_time(),
                ),
                db=self.session,
            )

        self.assertEqual(context.exception.status_code, 400)
        self.assertEqual(context.exception.detail, "Pet does not belong to owner")

    def test_create_appointment_rejects_consultation_from_another_pet(self) -> None:
        owner = create_or_get_owner(
            OwnerCreate(name="张女士", phone="13800000000"),
            db=self.session,
        )
        pet = create_pet(
            PetCreate(owner_id=owner.id, name="雪球", species="猫"),
            db=self.session,
        )
        other_pet = create_pet(
            PetCreate(owner_id=owner.id, name="花花", species="狗"),
            db=self.session,
        )
        consultation = create_consultation(
            ConsultationCreate(
                pet_id=other_pet.id,
                main_symptom="精神不好",
            ),
            db=self.session,
        )

        with self.assertRaises(HTTPException) as context:
            create_appointment(
                AppointmentCreate(
                    owner_id=owner.id,
                    pet_id=pet.id,
                    consultation_id=consultation.id,
                    appointment_time=future_business_time(),
                ),
                db=self.session,
            )

        self.assertEqual(context.exception.status_code, 400)
        self.assertEqual(context.exception.detail, "Consultation does not belong to pet")

    def test_doctor_appointment_slots_exclude_reserved_times_and_reject_duplicate(self) -> None:
        owner = create_or_get_owner(
            OwnerCreate(name="张女士", phone="13800000000"),
            db=self.session,
        )
        pet = create_pet(
            PetCreate(owner_id=owner.id, name="雪球", species="猫"),
            db=self.session,
        )
        doctor = Doctor(
            name="王医生",
            title="主治兽医",
            specialty="猫科",
            work_start="10:00",
            work_end="11:00",
        )
        other_doctor = Doctor(name="李医生", title="主治兽医", specialty="犬科")
        self.session.add_all([doctor, other_doctor])
        self.session.commit()
        self.session.refresh(doctor)
        self.session.refresh(other_doctor)
        appointment_time = future_business_time()

        slots_before = list_appointment_slots(
            appointment_date=appointment_time.date(),
            doctor_id=doctor.id,
            db=self.session,
        )
        self.assertEqual(
            [slot.appointment_time.time().strftime("%H:%M") for slot in slots_before],
            ["10:00", "10:30"],
        )
        self.assertIn(
            appointment_time,
            [slot.appointment_time for slot in slots_before],
        )

        create_appointment(
            AppointmentCreate(
                owner_id=owner.id,
                pet_id=pet.id,
                doctor_id=doctor.id,
                appointment_time=appointment_time,
            ),
            db=self.session,
        )

        slots_after = list_appointment_slots(
            appointment_date=appointment_time.date(),
            doctor_id=doctor.id,
            db=self.session,
        )
        self.assertNotIn(
            appointment_time,
            [slot.appointment_time for slot in slots_after],
        )
        other_doctor_slots = list_appointment_slots(
            appointment_date=appointment_time.date(),
            doctor_id=other_doctor.id,
            db=self.session,
        )
        self.assertIn(
            appointment_time,
            [slot.appointment_time for slot in other_doctor_slots],
        )
        no_doctor_slots = list_appointment_slots(
            appointment_date=appointment_time.date(),
            doctor_id=None,
            db=self.session,
        )
        self.assertIn(
            appointment_time,
            [slot.appointment_time for slot in no_doctor_slots],
        )

        with self.assertRaises(HTTPException) as context:
            create_appointment(
                AppointmentCreate(
                    owner_id=owner.id,
                    pet_id=pet.id,
                    doctor_id=doctor.id,
                    appointment_time=appointment_time,
                ),
                db=self.session,
            )

        self.assertEqual(context.exception.status_code, 409)
        self.assertEqual(context.exception.detail, "Appointment time is not available")

        with self.assertRaises(HTTPException) as outside_context:
            create_appointment(
                AppointmentCreate(
                    owner_id=owner.id,
                    pet_id=pet.id,
                    doctor_id=doctor.id,
                    appointment_time=appointment_time.replace(hour=9),
                ),
                db=self.session,
            )

        self.assertEqual(outside_context.exception.status_code, 400)
        self.assertEqual(
            outside_context.exception.detail,
            "Appointment time is outside working hours",
        )

    def test_appointment_options_resolve_names_and_list_doctors(self) -> None:
        owner = create_or_get_owner(
            OwnerCreate(name="张女士", phone="13800000000"),
            db=self.session,
        )
        pet = create_pet(
            PetCreate(owner_id=owner.id, name="雪球", species="猫"),
            db=self.session,
        )
        doctor = Doctor(
            name="王医生",
            title="主治兽医",
            specialty="猫科",
            bio="擅长猫科内科和疫苗免疫咨询。",
            work_start="10:00",
            work_end="16:00",
        )
        self.session.add(doctor)
        self.session.commit()

        options = list_appointment_options(
            owner_name="张",
            pet_name="雪球",
            db=self.session,
        )

        self.assertEqual([item.id for item in options.owners], [owner.id])
        self.assertEqual([item.id for item in options.pets], [pet.id])
        self.assertEqual(len(options.doctors), 1)
        self.assertEqual(options.doctors[0].name, "王医生")
        self.assertEqual(options.doctors[0].bio, "擅长猫科内科和疫苗免疫咨询。")

    def test_appointment_options_do_not_list_private_records_without_owner_filter(self) -> None:
        owner = create_or_get_owner(
            OwnerCreate(name="Owner A", phone="13800000000"),
            db=self.session,
        )
        create_pet(
            PetCreate(owner_id=owner.id, name="Pet A", species="cat"),
            db=self.session,
        )
        doctor = Doctor(name="Doctor A", title="Vet", specialty="cat")
        self.session.add(doctor)
        self.session.commit()

        no_identity_options = list_appointment_options(db=self.session)
        pet_only_options = list_appointment_options(pet_name="Pet A", db=self.session)

        self.assertEqual(no_identity_options.owners, [])
        self.assertEqual(no_identity_options.pets, [])
        self.assertEqual(len(no_identity_options.doctors), 1)
        self.assertEqual(pet_only_options.owners, [])
        self.assertEqual(pet_only_options.pets, [])
        self.assertEqual(len(pet_only_options.doctors), 1)

    def test_general_slots_respect_single_working_doctor_capacity(self) -> None:
        owner = create_or_get_owner(
            OwnerCreate(name="张女士", phone="13800000000"),
            db=self.session,
        )
        pet = create_pet(
            PetCreate(owner_id=owner.id, name="雪球", species="猫"),
            db=self.session,
        )
        doctor = Doctor(
            name="王医生",
            title="主治兽医",
            specialty="猫科",
            work_start="10:00",
            work_end="11:00",
        )
        self.session.add(doctor)
        self.session.commit()
        self.session.refresh(doctor)
        appointment_time = future_business_time()

        create_appointment(
            AppointmentCreate(
                owner_id=owner.id,
                pet_id=pet.id,
                doctor_id=doctor.id,
                appointment_time=appointment_time,
            ),
            db=self.session,
        )

        general_slots = list_appointment_slots(
            appointment_date=appointment_time.date(),
            doctor_id=None,
            db=self.session,
        )

        self.assertNotIn(
            appointment_time,
            [slot.appointment_time for slot in general_slots],
        )

    def test_general_bookings_exhaust_all_working_doctor_capacity(self) -> None:
        owners_and_pets = []
        for index in range(4):
            owner = create_or_get_owner(
                OwnerCreate(name=f"用户{index}", phone=f"1380000000{index}"),
                db=self.session,
            )
            pet = create_pet(
                PetCreate(owner_id=owner.id, name=f"宠物{index}", species="猫"),
                db=self.session,
            )
            owners_and_pets.append((owner, pet))
        doctors = [
            Doctor(
                name=f"医生{index}",
                title="主治兽医",
                specialty="综合门诊",
                work_start="10:00",
                work_end="11:00",
            )
            for index in range(3)
        ]
        self.session.add_all(doctors)
        self.session.commit()
        for doctor in doctors:
            self.session.refresh(doctor)
        appointment_time = future_business_time()

        for owner, pet in owners_and_pets[:3]:
            create_appointment(
                AppointmentCreate(
                    owner_id=owner.id,
                    pet_id=pet.id,
                    appointment_time=appointment_time,
                ),
                db=self.session,
            )

        general_slots = list_appointment_slots(
            appointment_date=appointment_time.date(),
            doctor_id=None,
            db=self.session,
        )
        self.assertNotIn(
            appointment_time,
            [slot.appointment_time for slot in general_slots],
        )

        with self.assertRaises(HTTPException) as general_context:
            owner, pet = owners_and_pets[3]
            create_appointment(
                AppointmentCreate(
                    owner_id=owner.id,
                    pet_id=pet.id,
                    appointment_time=appointment_time,
                ),
                db=self.session,
            )
        self.assertEqual(general_context.exception.status_code, 409)

        with self.assertRaises(HTTPException) as doctor_context:
            owner, pet = owners_and_pets[3]
            create_appointment(
                AppointmentCreate(
                    owner_id=owner.id,
                    pet_id=pet.id,
                    doctor_id=doctors[0].id,
                    appointment_time=appointment_time,
                ),
                db=self.session,
            )
        self.assertEqual(doctor_context.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
