"""Admin endpoint guard tests + audit log tests using SQLite in-memory DB."""
from datetime import datetime, timedelta
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import set_session_factory
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models.entities import (
    AdminUser,
    Appointment,
    AuditLog,
    Doctor,
    Owner,
    Pet,
)
from app.models.entities import ServicePrice  # noqa: F401


class AdminGuardsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False
        )

        def override_get_db():
            db = self.session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)

        # Inject test session factory into audit middleware
        set_session_factory(self.session_factory)

        self.client = TestClient(app)
        self.db = self.session_factory()

        # Seed test users
        self.admin = AdminUser(
            username="guard_admin",
            password_hash=hash_password("pw"),
            role="admin",
            is_active=True,
        )
        self.doctor_user = AdminUser(
            username="guard_doctor",
            password_hash=hash_password("pw"),
            role="doctor",
            is_active=True,
        )
        self.reception_user = AdminUser(
            username="guard_reception",
            password_hash=hash_password("pw"),
            role="reception",
            is_active=True,
        )
        self.db.add_all([self.admin, self.doctor_user, self.reception_user])
        self.db.commit()

        # Get tokens
        self.admin_token = self._login("guard_admin", "pw")
        self.doctor_token = self._login("guard_doctor", "pw")
        self.reception_token = self._login("guard_reception", "pw")

    def tearDown(self) -> None:
        set_session_factory(None)
        self.db.close()
        app.dependency_overrides.clear()
        get_settings.cache_clear()

    def _login(self, username, password) -> str:
        resp = self.client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        return resp.json()["access_token"]

    def _setup_appointment(self):
        """Create owner+pet+appointment and return appointment_id."""
        owner = Owner(name="预约测试", phone="13900000001")
        self.db.add(owner)
        self.db.commit()
        pet = Pet(name="测试宠物", species="狗", owner_id=owner.id)
        self.db.add(pet)
        self.db.commit()
        appt = Appointment(
            owner_id=owner.id,
            pet_id=pet.id,
            appointment_time=datetime.now() + timedelta(days=1),
            status="pending",
        )
        self.db.add(appt)
        self.db.commit()
        return appt.id

    # --- unauthenticated ---

    def test_admin_doctors_create_unauthenticated_401(self) -> None:
        resp = self.client.post(
            "/api/admin/doctors",
            json={"name": "张医生", "title": "主治", "specialty": "内科"},
        )
        self.assertEqual(resp.status_code, 401)

    # --- role mismatch ---

    def test_admin_doctors_create_with_doctor_token_403(self) -> None:
        resp = self.client.post(
            "/api/admin/doctors",
            json={"name": "王医生", "title": "主治", "specialty": "外科"},
            headers={"Authorization": f"Bearer {self.doctor_token}"},
        )
        self.assertEqual(resp.status_code, 403)

    def test_admin_service_prices_with_reception_403(self) -> None:
        resp = self.client.post(
            "/api/admin/service-prices",
            json={"category": "检查", "name": "血常规", "price": 80.0},
            headers={"Authorization": f"Bearer {self.reception_token}"},
        )
        self.assertEqual(resp.status_code, 403)

    # --- success cases ---

    def test_admin_doctors_create_with_admin_token_201(self) -> None:
        resp = self.client.post(
            "/api/admin/doctors",
            json={"name": "刘医生", "title": "主任", "specialty": "骨科"},
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["name"], "刘医生")

    def test_admin_appointment_update_with_reception_200(self) -> None:
        appt_id = self._setup_appointment()
        resp = self.client.put(
            f"/api/admin/appointments/{appt_id}",
            json={"status": "confirmed"},
            headers={"Authorization": f"Bearer {self.reception_token}"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "confirmed")

    def test_admin_appointment_update_with_doctor_200(self) -> None:
        appt_id = self._setup_appointment()
        resp = self.client.put(
            f"/api/admin/appointments/{appt_id}",
            json={"status": "completed"},
            headers={"Authorization": f"Bearer {self.doctor_token}"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "completed")

    def test_admin_statistics_with_admin_200(self) -> None:
        resp = self.client.get(
            "/api/admin/statistics",
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("total_owners", resp.json())

    def test_admin_statistics_with_reception_403(self) -> None:
        resp = self.client.get(
            "/api/admin/statistics",
            headers={"Authorization": f"Bearer {self.reception_token}"},
        )
        self.assertEqual(resp.status_code, 403)

    # --- audit log ---

    def test_audit_log_records_admin_write(self) -> None:
        before = self.db.query(AuditLog).count()

        resp = self.client.post(
            "/api/admin/doctors",
            json={"name": "审计测试医生", "title": "测试", "specialty": "全科"},
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )
        self.assertEqual(resp.status_code, 201)

        after = self.db.query(AuditLog).filter(
            AuditLog.method == "POST",
            AuditLog.path == "/api/admin/doctors",
            AuditLog.status_code == 201,
            AuditLog.username == "guard_admin",
        ).count()
        self.assertGreater(after, before)

    def test_audit_log_records_failed_403(self) -> None:
        before = self.db.query(AuditLog).count()

        resp = self.client.post(
            "/api/admin/doctors",
            json={"name": "越权测试医生", "title": "测试", "specialty": "全科"},
            headers={"Authorization": f"Bearer {self.doctor_token}"},
        )
        self.assertEqual(resp.status_code, 403)

        after_count = self.db.query(AuditLog).filter(
            AuditLog.method == "POST",
            AuditLog.path == "/api/admin/doctors",
            AuditLog.status_code == 403,
            AuditLog.username == "guard_doctor",
        ).count()
        self.assertGreater(after_count, before)

    def test_audit_log_skips_get(self) -> None:
        before = self.db.query(AuditLog).count()

        self.client.get(
            "/api/admin/statistics",
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )

        after = self.db.query(AuditLog).count()
        self.assertEqual(after, before)

    def test_audit_log_list_endpoint_admin_only(self) -> None:
        # admin -> 200
        resp = self.client.get(
            "/api/admin/audit-logs",
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )
        self.assertEqual(resp.status_code, 200)

        # reception -> 403
        resp = self.client.get(
            "/api/admin/audit-logs",
            headers={"Authorization": f"Bearer {self.reception_token}"},
        )
        self.assertEqual(resp.status_code, 403)

        # no token -> 401
        resp = self.client.get("/api/admin/audit-logs")
        self.assertEqual(resp.status_code, 401)

    def test_audit_log_list_pagination(self) -> None:
        # Create 3 audit entries via write operations
        for i in range(3):
            self.client.post(
                "/api/admin/doctors",
                json={"name": f"分页医生{i}", "title": "测试", "specialty": "全科"},
                headers={"Authorization": f"Bearer {self.admin_token}"},
            )

        resp = self.client.get(
            "/api/admin/audit-logs?limit=2",
            headers={"Authorization": f"Bearer {self.admin_token}"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data), 2)
        # Verify descending order
        for i in range(len(data) - 1):
            self.assertGreaterEqual(
                data[i]["created_at"], data[i + 1]["created_at"]
            )


if __name__ == "__main__":
    unittest.main()