from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.api.routes import router
from app.core.config import get_settings
from app.core.database import Base, engine
from app.models import entities  # noqa: F401

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Pet hospital triage, pet profile and appointment MVP API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def create_tables() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_consultation_source_column()


def ensure_consultation_source_column() -> None:
    inspector = inspect(engine)
    if not inspector.has_table("consultation"):
        return
    columns = {column["name"] for column in inspector.get_columns("consultation")}
    if "source" in columns:
        return
    with engine.begin() as connection:
        connection.execute(
            text(
                "ALTER TABLE consultation "
                "ADD COLUMN source VARCHAR(40) NOT NULL DEFAULT 'rule_based'"
            )
        )


app.include_router(router)
