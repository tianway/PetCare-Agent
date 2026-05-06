"""Auth endpoint tests using SQLite in-memory DB."""
from datetime import datetime
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.core.deps import get_current_user, require_roles
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.main import app
from app.models.entities import AdminUser  # noqa: F401
from app.models.entities import Doctor


class AuthTest(unittest.TestCase):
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
        self.client = TestClient(app)
        self.db = session_factory()

    def tearDown(self) -> None:
        self.db.close()
        app.dependency_overrides.clear()
        get_settings.cache_clear()

    # --- password utilities ---

    def test_hash_password_produces_different_hashes(self) -> None:
        h1 = hash_password("pw")
        h2 = hash_password("pw")
        self.assertNotEqual(h1, h2)

    def test_verify_password_correct(self) -> None:
        h = hash_password("secret")
        self.assertTrue(verify_password("secret", h))

    def test_verify_password_wrong(self) -> None:
        h = hash_password("secret")
        self.assertFalse(verify_password("wrong", h))

    # --- JWT utilities ---

    def test_create_and_decode_token(self) -> None:
        token = create_access_token(sub="alice", role="admin")
        payload = decode_access_token(token)
        self.assertEqual(payload["sub"], "alice")
        self.assertEqual(payload["role"], "admin")

    def test_decode_invalid_token_raises(self) -> None:
        from jose import JWTError
        with self.assertRaises(JWTError):
            decode_access_token("not.a.token")

    # --- login success ---

    def test_login_success(self) -> None:
        admin = AdminUser(
            username="admin",
            password_hash=hash_password("petcare123"),
            role="admin",
            is_active=True,
        )
        self.db.add(admin)
        self.db.commit()

        resp = self.client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "petcare123"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["token_type"], "bearer")
        self.assertEqual(data["user"]["username"], "admin")
        self.assertEqual(data["user"]["role"], "admin")

    # --- login failures ---

    def test_login_wrong_password(self) -> None:
        admin = AdminUser(
            username="admin2",
            password_hash=hash_password("correct"),
            role="admin",
            is_active=True,
        )
        self.db.add(admin)
        self.db.commit()

        resp = self.client.post(
            "/api/auth/login",
            json={"username": "admin2", "password": "wrong"},
        )
        self.assertEqual(resp.status_code, 401)
        self.assertIn("用户名或密码错误", resp.json()["detail"])

    def test_login_user_not_found(self) -> None:
        resp = self.client.post(
            "/api/auth/login",
            json={"username": "nobody", "password": "any"},
        )
        self.assertEqual(resp.status_code, 401)
        self.assertIn("用户名或密码错误", resp.json()["detail"])

    def test_login_inactive_user(self) -> None:
        admin = AdminUser(
            username="inactive",
            password_hash=hash_password("petcare123"),
            role="admin",
            is_active=False,
        )
        self.db.add(admin)
        self.db.commit()

        resp = self.client.post(
            "/api/auth/login",
            json={"username": "inactive", "password": "petcare123"},
        )
        self.assertEqual(resp.status_code, 401)
        self.assertIn("用户名或密码错误", resp.json()["detail"])

    # --- /auth/me ---

    def test_me_with_valid_token(self) -> None:
        admin = AdminUser(
            username="me_test",
            password_hash=hash_password("pw"),
            role="doctor",
            is_active=True,
        )
        self.db.add(admin)
        self.db.commit()

        login_resp = self.client.post(
            "/api/auth/login",
            json={"username": "me_test", "password": "pw"},
        )
        token = login_resp.json()["access_token"]

        me_resp = self.client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(me_resp.status_code, 200)
        self.assertEqual(me_resp.json()["username"], "me_test")
        self.assertEqual(me_resp.json()["role"], "doctor")

    def test_me_without_token(self) -> None:
        resp = self.client.get("/api/auth/me")
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.json()["detail"], "未登录")

    def test_me_with_invalid_token(self) -> None:
        resp = self.client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer not.a.valid.token"},
        )
        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.json()["detail"], "token 无效")

    # --- require_roles ---

    def test_require_roles_allows_match(self) -> None:
        """admin role passes require_roles('admin')"""
        admin_user = AdminUser(
            username="admin_role_test",
            password_hash=hash_password("pw"),
            role="admin",
            is_active=True,
        )
        self.db.add(admin_user)
        self.db.commit()

        login_resp = self.client.post(
            "/api/auth/login",
            json={"username": "admin_role_test", "password": "pw"},
        )
        admin_token = login_resp.json()["access_token"]

        # Create a mini app with a route that requires admin role
        from fastapi import Depends
        from app.core.deps import require_roles

        demo_app = FastAPI()

        @demo_app.get("/demo")
        def demo(user=Depends(require_roles("admin"))):
            return {"role": user.role}

        # Override db for demo app
        from app.core.database import get_db
        demo_app.dependency_overrides[get_db] = lambda: self.db

        client = TestClient(demo_app)
        resp = client.get("/demo", headers={"Authorization": f"Bearer {admin_token}"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["role"], "admin")

    def test_require_roles_rejects_non_match(self) -> None:
        """doctor role rejected by require_roles('admin')"""
        doctor = AdminUser(
            username="doctor_role_test",
            password_hash=hash_password("pw"),
            role="doctor",
            is_active=True,
        )
        self.db.add(doctor)
        self.db.commit()

        login_resp = self.client.post(
            "/api/auth/login",
            json={"username": "doctor_role_test", "password": "pw"},
        )
        doctor_token = login_resp.json()["access_token"]

        from fastapi import Depends
        from app.core.deps import require_roles

        demo_app = FastAPI()

        @demo_app.get("/demo")
        def demo(user=Depends(require_roles("admin"))):
            return {"role": user.role}

        from app.core.database import get_db
        demo_app.dependency_overrides[get_db] = lambda: self.db

        client = TestClient(demo_app)
        resp = client.get("/demo", headers={"Authorization": f"Bearer {doctor_token}"})
        self.assertEqual(resp.status_code, 403)
        self.assertIn("权限不足", resp.json()["detail"])


if __name__ == "__main__":
    unittest.main()
