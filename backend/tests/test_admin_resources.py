from datetime import datetime, timedelta
import unittest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.audit import set_session_factory
from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models import entities  # noqa: F401  ensure all models are registered
from app.models.entities import AdminUser


class AdminResourcesHttpTest(unittest.TestCase):
    def setUp(self) -> None:
        engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(bind=engine)
        session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

        def override_get_db():
            db = session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None)
        set_session_factory(session_factory)

        self.client = TestClient(app)
        self.db = session_factory()

        # Seed admin user for auth
        admin = AdminUser(
            username="res_admin",
            password_hash=hash_password("pw"),
            role="admin",
            is_active=True,
        )
        self.db.add(admin)
        self.db.commit()

        resp = self.client.post(
            "/api/auth/login",
            json={"username": "res_admin", "password": "pw"},
        )
        self.admin_token = resp.json()["access_token"]

    def tearDown(self) -> None:
        set_session_factory(None)
        self.db.close()
        app.dependency_overrides.clear()
        get_settings.cache_clear()

    def _headers(self):
        return {"Authorization": f"Bearer {self.admin_token}"}

    # ---------- doctors ----------

    def test_doctor_create_list_update_filter_inactive(self) -> None:
        created = self.client.post(
            "/api/admin/doctors",
            json={
                "name": "李建国",
                "title": "主任兽医师",
                "specialty": "犬猫内科",
                "years_of_experience": 18,
            },
            headers=self._headers(),
        )
        self.assertEqual(created.status_code, 201)
        doctor_id = created.json()["id"]
        self.assertTrue(created.json()["is_active"])

        # default list should include the active doctor
        listing = self.client.get("/api/doctors")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.json()), 1)

        # update only specialty without disturbing other fields
        updated = self.client.put(
            f"/api/admin/doctors/{doctor_id}",
            json={"specialty": "犬猫内科 / 消化"},
            headers=self._headers(),
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["specialty"], "犬猫内科 / 消化")
        self.assertEqual(updated.json()["title"], "主任兽医师")  # untouched

        # deactivate; default list filters them out
        self.client.put(
            f"/api/admin/doctors/{doctor_id}",
            json={"is_active": False},
            headers=self._headers(),
        )
        active_only = self.client.get("/api/doctors")
        self.assertEqual(active_only.json(), [])
        all_doctors = self.client.get("/api/doctors", params={"active_only": False})
        self.assertEqual(len(all_doctors.json()), 1)

    def test_admin_update_unknown_doctor_returns_404(self) -> None:
        response = self.client.put(
            "/api/admin/doctors/9999",
            json={"name": "x"},
            headers=self._headers(),
        )
        self.assertEqual(response.status_code, 404)

    # ---------- service prices ----------

    def test_service_price_filter_by_category(self) -> None:
        self.client.post(
            "/api/admin/service-prices",
            json={"category": "疫苗", "name": "猫三联", "price": 120.0, "unit": "次"},
            headers=self._headers(),
        )
        self.client.post(
            "/api/admin/service-prices",
            json={"category": "驱虫", "name": "体内驱虫", "price": 50.0, "unit": "次"},
            headers=self._headers(),
        )

        vaccines = self.client.get("/api/service-prices", params={"category": "疫苗"})
        self.assertEqual(vaccines.status_code, 200)
        self.assertEqual(len(vaccines.json()), 1)
        self.assertEqual(vaccines.json()[0]["name"], "猫三联")

        all_items = self.client.get("/api/service-prices")
        self.assertEqual(len(all_items.json()), 2)

    def test_service_price_rejects_negative_price(self) -> None:
        response = self.client.post(
            "/api/admin/service-prices",
            json={"category": "疫苗", "name": "test", "price": -1.0},
            headers=self._headers(),
        )
        self.assertEqual(response.status_code, 422)

    # ---------- sale pets ----------

    def test_sale_pet_listing_filters_status_and_species(self) -> None:
        cat = self.client.post(
            "/api/admin/sale-pets",
            json={"name": "奶茶", "species": "猫", "breed": "英短", "price": 3800.0},
            headers=self._headers(),
        )
        self.assertEqual(cat.status_code, 201)
        cat_id = cat.json()["id"]

        self.client.post(
            "/api/admin/sale-pets",
            json={"name": "豆豆", "species": "犬", "breed": "比熊", "price": 2600.0},
            headers=self._headers(),
        )

        # mark cat as sold
        sold = self.client.put(
            f"/api/admin/sale-pets/{cat_id}",
            json={"status": "sold"},
            headers=self._headers(),
        )
        self.assertEqual(sold.status_code, 200)
        self.assertEqual(sold.json()["status"], "sold")

        # default available_only hides sold cat
        default_listing = self.client.get("/api/sale-pets")
        self.assertEqual(len(default_listing.json()), 1)
        self.assertEqual(default_listing.json()[0]["name"], "豆豆")

        # species filter
        cats = self.client.get(
            "/api/sale-pets",
            params={"species": "猫", "available_only": False},
        )
        self.assertEqual(len(cats.json()), 1)
        self.assertEqual(cats.json()[0]["status"], "sold")

    # ---------- statistics ----------

    def test_statistics_aggregates_existing_data(self) -> None:
        # seed some core flow data
        owner_id = self.client.post(
            "/api/owners",
            json={"name": "张女士", "phone": "13800000000"},
        ).json()["id"]
        pet_id = self.client.post(
            "/api/pets",
            json={"owner_id": owner_id, "name": "雪球", "species": "猫"},
        ).json()["id"]
        self.client.post(
            "/api/consultations",
            json={
                "pet_id": pet_id,
                "main_symptom": "腹泻 3 天，没有便血",
                "risk_level": "中风险",
                "summary": "...",
                "suggestion": "...",
                "source": "rule_based",
            },
        )
        self.client.post(
            "/api/consultations",
            json={
                "pet_id": pet_id,
                "main_symptom": "持续呕吐，疑似误食",
                "risk_level": "高风险",
                "summary": "...",
                "suggestion": "...",
                "source": "dify",
            },
        )
        self.client.post(
            "/api/appointments",
            json={
                "owner_id": owner_id,
                "pet_id": pet_id,
                "appointment_time": (datetime.now() + timedelta(days=1)).isoformat(),
            },
        )

        # admin resources
        self.client.post(
            "/api/admin/doctors",
            json={"name": "李医生", "title": "主任", "specialty": "内科"},
            headers=self._headers(),
        )
        self.client.post(
            "/api/admin/service-prices",
            json={"category": "疫苗", "name": "猫三联", "price": 120.0},
            headers=self._headers(),
        )
        self.client.post(
            "/api/admin/sale-pets",
            json={"name": "奶茶", "species": "猫", "price": 3800.0},
            headers=self._headers(),
        )

        stats = self.client.get("/api/admin/statistics", headers=self._headers())
        self.assertEqual(stats.status_code, 200)
        body = stats.json()

        self.assertEqual(body["total_owners"], 1)
        self.assertEqual(body["total_pets"], 1)
        self.assertEqual(body["total_consultations"], 2)
        self.assertEqual(body["consultations_today"], 2)
        self.assertEqual(body["consultations_by_risk"], {"中风险": 1, "高风险": 1})
        self.assertEqual(body["consultations_by_source"], {"rule_based": 1, "dify": 1})
        self.assertEqual(body["total_appointments"], 1)
        self.assertEqual(body["pending_appointments"], 1)
        self.assertEqual(body["total_doctors"], 1)
        self.assertEqual(body["total_service_items"], 1)
        self.assertEqual(body["total_sale_pets_available"], 1)


if __name__ == "__main__":
    unittest.main()
