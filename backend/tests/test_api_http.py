from datetime import datetime, timedelta
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import app
from app.models import entities  # noqa: F401
from app.models.entities import Doctor


class PetCareHttpApiTest(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        self.session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

        def override_get_db():
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        get_settings.cache_clear()

    def test_health_endpoint(self) -> None:
        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_http_core_flow_and_relationship_validation(self) -> None:
        triage = self.client.post(
            "/api/agent/triage",
            json={
                "text": "猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
                "pet_name": "雪球",
                "species": "猫",
                "duration": "3天",
                "mental_status": "精神较差",
                "appetite": "食欲下降",
                "excretion": "腹泻，无便血",
            },
        )
        self.assertEqual(triage.status_code, 200)
        triage_data = triage.json()
        self.assertEqual(triage_data["risk_level"], "中风险")
        self.assertIn("宠物名称：雪球", triage_data["summary"])

        owner = self.client.post(
            "/api/owners",
            json={"name": "张女士", "phone": "13800000000"},
        )
        self.assertEqual(owner.status_code, 201)
        owner_id = owner.json()["id"]

        pet = self.client.post(
            "/api/pets",
            json={
                "owner_id": owner_id,
                "name": "雪球",
                "species": "猫",
                "breed": "英短",
            },
        )
        self.assertEqual(pet.status_code, 201)
        pet_id = pet.json()["id"]
        db = self.session_factory()
        doctor = Doctor(
            name="王医生",
            title="主治兽医",
            specialty="猫科",
            bio="擅长猫科内科和疫苗免疫咨询。",
            work_start="10:00",
            work_end="16:00",
        )
        db.add(doctor)
        db.commit()
        db.refresh(doctor)
        doctor_id = doctor.id
        db.close()
        options = self.client.get(
            "/api/appointment-options",
            params={"owner_name": "张", "pet_name": "雪球"},
        )
        self.assertEqual(options.status_code, 200)
        options_data = options.json()
        self.assertEqual(options_data["owners"][0]["id"], owner_id)
        self.assertEqual(options_data["pets"][0]["id"], pet_id)
        self.assertEqual(options_data["doctors"][0]["name"], "王医生")

        consultation = self.client.post(
            "/api/consultations",
            json={
                "pet_id": pet_id,
                "main_symptom": "猫咪腹泻 3 天，食欲下降，精神不好，没有便血。",
                "risk_level": triage_data["risk_level"],
                "summary": triage_data["summary"],
                "suggestion": triage_data["suggestion"],
                "source": triage_data["source"],
            },
        )
        self.assertEqual(consultation.status_code, 201)
        consultation_data = consultation.json()
        consultation_id = consultation_data["id"]
        self.assertEqual(consultation_data["source"], triage_data["source"])
        appointment_time = (datetime.now() + timedelta(days=1)).replace(
            hour=10,
            minute=0,
            second=0,
            microsecond=0,
        )
        slots = self.client.get(
            "/api/appointment-slots",
            params={"date": appointment_time.date().isoformat(), "doctor_id": doctor_id},
        )
        self.assertEqual(slots.status_code, 200)
        self.assertIn(
            appointment_time.isoformat(),
            [slot["appointment_time"] for slot in slots.json()],
        )

        appointment = self.client.post(
            "/api/appointments",
            json={
                "owner_id": owner_id,
                "pet_id": pet_id,
                "doctor_id": doctor_id,
                "consultation_id": consultation_id,
                "appointment_time": appointment_time.isoformat(),
                "remark": "预问诊后预约内科检查",
            },
        )
        self.assertEqual(appointment.status_code, 201)
        self.assertEqual(appointment.json()["status"], "pending")
        slots_after = self.client.get(
            "/api/appointment-slots",
            params={"date": appointment_time.date().isoformat(), "doctor_id": doctor_id},
        )
        self.assertEqual(slots_after.status_code, 200)
        self.assertNotIn(
            appointment_time.isoformat(),
            [slot["appointment_time"] for slot in slots_after.json()],
        )

        duplicate_appointment = self.client.post(
            "/api/appointments",
            json={
                "owner_id": owner_id,
                "pet_id": pet_id,
                "doctor_id": doctor_id,
                "consultation_id": consultation_id,
                "appointment_time": appointment_time.isoformat(),
            },
        )
        self.assertEqual(duplicate_appointment.status_code, 409)
        self.assertEqual(
            duplicate_appointment.json()["detail"],
            "Appointment time is not available",
        )

        bad_appointment = self.client.post(
            "/api/appointments",
            json={
                "owner_id": owner_id,
                "pet_id": pet_id,
                "consultation_id": consultation_id + 100,
                "appointment_time": (datetime.now() + timedelta(days=1)).isoformat(),
            },
        )
        self.assertEqual(bad_appointment.status_code, 404)
        self.assertEqual(bad_appointment.json()["detail"], "Consultation not found")

    def test_triage_endpoint_uses_dify_provider_fallback(self) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(
            agent_provider="dify",
            _env_file=None,
        )

        response = self.client.post(
            "/api/agent/triage",
            json={
                "text": "猫咪腹泻 3 天",
                "pet_name": "雪球",
                "species": "猫",
                "duration": "3天",
                "mental_status": "精神较差",
                "appetite": "食欲下降",
                "excretion": "腹泻",
            },
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["risk_level"], "中风险")
        self.assertEqual(data["source"], "dify_fallback")

    def test_triage_endpoint_rejects_unknown_agent_provider(self) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(
            agent_provider="unknown",
            _env_file=None,
        )

        response = self.client.post(
            "/api/agent/triage",
            json={"text": "猫咪腹泻 3 天"},
        )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.json()["detail"],
            "Unsupported triage agent provider: unknown",
        )


if __name__ == "__main__":
    unittest.main()
