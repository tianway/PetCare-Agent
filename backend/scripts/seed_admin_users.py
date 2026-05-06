"""Seed admin users for testing. Run: python scripts/seed_admin_users.py"""
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models.entities import AdminUser


def upsert_user(session, username: str, password: str, role: str, display_name: str | None) -> str:
    existing = session.query(AdminUser).filter(AdminUser.username == username).first()
    if existing:
        return "已存在"
    user = AdminUser(
        username=username,
        password_hash=hash_password(password),
        role=role,
        display_name=display_name,
        is_active=True,
    )
    session.add(user)
    session.commit()
    return "已创建"


def main() -> None:
    session = SessionLocal()
    try:
        # Ensure admin_user table and columns exist (in case run before first startup migration)
        from sqlalchemy import inspect
        inspector = inspect(engine)
        existing_columns: set[str] = set()
        if inspector.has_table("admin_user"):
            existing_columns = {col["name"] for col in inspector.get_columns("admin_user")}

        with engine.begin() as conn:
            if not inspector.has_table("admin_user"):
                conn.execute(text(
                    "CREATE TABLE admin_user ("
                    "id INT AUTO_INCREMENT PRIMARY KEY,"
                    "username VARCHAR(80) UNIQUE NOT NULL,"
                    "role VARCHAR(30) NOT NULL DEFAULT 'reception',"
                    "password_hash VARCHAR(255) NOT NULL,"
                    "created_at DATETIME DEFAULT CURRENT_TIMESTAMP,"
                    "display_name VARCHAR(80) NULL,"
                    "doctor_id INT NULL,"
                    "is_active BOOLEAN NOT NULL DEFAULT 1,"
                    "last_login_at DATETIME NULL"
                    ")"
                ))
            else:
                # Ensure new columns exist
                if "display_name" not in existing_columns:
                    conn.execute(text("ALTER TABLE admin_user ADD COLUMN display_name VARCHAR(80) NULL"))
                if "doctor_id" not in existing_columns:
                    conn.execute(text("ALTER TABLE admin_user ADD COLUMN doctor_id INT NULL"))
                if "is_active" not in existing_columns:
                    conn.execute(text("ALTER TABLE admin_user ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"))
                if "last_login_at" not in existing_columns:
                    conn.execute(text("ALTER TABLE admin_user ADD COLUMN last_login_at DATETIME NULL"))

        users = [
            ("admin", "petcare123", "admin", "系统管理员"),
            ("doctor1", "petcare123", "doctor", "张医生"),
            ("reception1", "petcare123", "reception", "前台小王"),
        ]
        for username, password, role, display_name in users:
            status = upsert_user(session, username, password, role, display_name)
            print(f"{username}: {status}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
