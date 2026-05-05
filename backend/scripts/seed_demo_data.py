"""Seed demo data for doctors, service prices and sale pets.

Run from the backend/ directory after the FastAPI app has created the tables
(e.g. start the server once, or run this script while pointing at a database
that already has the latest schema):

    python scripts/seed_demo_data.py             # idempotent: skips existing rows by name
    python scripts/seed_demo_data.py --reset     # wipes the three tables first

The script is safe to re-run; it matches existing rows by their natural keys
(doctor.name, service_price.name, sale_pet.name + species) and skips them.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running as `python scripts/seed_demo_data.py` from backend/
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.models import entities  # noqa: F401,E402  ensure all models are registered
from app.models.entities import Doctor, SalePet, ServicePrice  # noqa: E402


DOCTORS: list[dict] = [
    {
        "name": "李建国",
        "title": "主任兽医师",
        "specialty": "犬猫内科 / 消化系统疾病",
        "years_of_experience": 18,
        "bio": "擅长犬猫消化系统、肝胆胰疾病诊治，曾任宠物医院内科主任。",
        "phone": "13800000001",
    },
    {
        "name": "王雪",
        "title": "副主任兽医师",
        "specialty": "犬猫外科 / 软组织手术",
        "years_of_experience": 12,
        "bio": "擅长绝育、肿物切除、骨科和软组织手术。",
        "phone": "13800000002",
    },
    {
        "name": "陈敏",
        "title": "主治兽医师",
        "specialty": "皮肤病 / 耳鼻喉",
        "years_of_experience": 8,
        "bio": "专注皮肤过敏、真菌感染、外耳道疾病。",
        "phone": "13800000003",
    },
    {
        "name": "周航",
        "title": "影像兽医师",
        "specialty": "影像诊断 / B超 / DR",
        "years_of_experience": 6,
        "bio": "负责本院 B 超、DR、CT 影像诊断。",
        "phone": "13800000004",
    },
    {
        "name": "刘思琪",
        "title": "执业兽医师",
        "specialty": "口腔 / 牙科",
        "years_of_experience": 5,
        "bio": "犬猫洁牙、拔牙、牙周病治疗。",
        "phone": "13800000005",
    },
]

SERVICE_PRICES: list[dict] = [
    # 疫苗
    {"category": "疫苗", "name": "猫三联疫苗", "price": 120.0, "unit": "次",
     "description": "预防猫瘟、猫鼻支、猫杯状病毒"},
    {"category": "疫苗", "name": "猫狂犬疫苗", "price": 80.0, "unit": "次"},
    {"category": "疫苗", "name": "犬四联疫苗", "price": 100.0, "unit": "次",
     "description": "预防犬瘟热、犬细小、犬副流感、犬腺病毒"},
    {"category": "疫苗", "name": "犬八联疫苗", "price": 130.0, "unit": "次"},
    {"category": "疫苗", "name": "犬狂犬疫苗", "price": 60.0, "unit": "次"},
    # 驱虫
    {"category": "驱虫", "name": "体内驱虫（小型犬猫）", "price": 50.0, "unit": "次"},
    {"category": "驱虫", "name": "体外驱虫（福来恩）", "price": 90.0, "unit": "次"},
    {"category": "驱虫", "name": "体内外联合驱虫（大宠爱）", "price": 110.0, "unit": "次"},
    # 美容
    {"category": "美容", "name": "猫咪基础洗澡", "price": 80.0, "unit": "次"},
    {"category": "美容", "name": "犬基础洗澡（小型犬）", "price": 70.0, "unit": "次"},
    {"category": "美容", "name": "犬基础洗澡（大型犬）", "price": 150.0, "unit": "次"},
    {"category": "美容", "name": "宠物剪毛造型", "price": 180.0, "unit": "次"},
    # 绝育
    {"category": "绝育", "name": "公猫绝育", "price": 600.0, "unit": "次"},
    {"category": "绝育", "name": "母猫绝育", "price": 1200.0, "unit": "次"},
    {"category": "绝育", "name": "公犬绝育（小型）", "price": 800.0, "unit": "次"},
    {"category": "绝育", "name": "母犬绝育（小型）", "price": 1500.0, "unit": "次"},
    # 检查
    {"category": "检查", "name": "血常规", "price": 80.0, "unit": "次"},
    {"category": "检查", "name": "生化全套", "price": 280.0, "unit": "次"},
    {"category": "检查", "name": "B 超检查", "price": 200.0, "unit": "次"},
    {"category": "检查", "name": "DR 影像", "price": 250.0, "unit": "次"},
    # 治疗
    {"category": "治疗", "name": "门诊基础诊疗费", "price": 50.0, "unit": "次"},
    {"category": "治疗", "name": "住院观察", "price": 200.0, "unit": "天"},
]

SALE_PETS: list[dict] = [
    {
        "name": "奶茶",
        "species": "猫",
        "breed": "英短银渐层",
        "age": "3个月",
        "gender": "母",
        "color": "银渐层",
        "price": 3800.0,
        "description": "DR 体检通过，已接种第一针猫三联，性格亲人。",
    },
    {
        "name": "可可",
        "species": "猫",
        "breed": "美短起司",
        "age": "4个月",
        "gender": "公",
        "color": "起司色",
        "price": 2800.0,
        "description": "活泼好动，已驱虫两次。",
    },
    {
        "name": "豆豆",
        "species": "犬",
        "breed": "比熊",
        "age": "2个月",
        "gender": "公",
        "color": "白色",
        "price": 2600.0,
        "description": "纯白比熊，已接种第一针犬四联。",
    },
    {
        "name": "拉拉",
        "species": "犬",
        "breed": "拉布拉多",
        "age": "3个月",
        "gender": "母",
        "color": "金色",
        "price": 4500.0,
        "description": "导盲犬血统，性格温顺，骨量大。",
    },
    {
        "name": "雪饼",
        "species": "犬",
        "breed": "柯基",
        "age": "3个月",
        "gender": "公",
        "color": "三色",
        "price": 5200.0,
        "description": "断尾完成，已接种第二针。",
    },
]


def upsert_doctor(db, data: dict) -> tuple[Doctor, bool]:
    existing = db.scalar(select(Doctor).where(Doctor.name == data["name"]))
    if existing:
        return existing, False
    doctor = Doctor(**data)
    db.add(doctor)
    return doctor, True


def upsert_service_price(db, data: dict) -> tuple[ServicePrice, bool]:
    existing = db.scalar(select(ServicePrice).where(ServicePrice.name == data["name"]))
    if existing:
        return existing, False
    price = ServicePrice(**data)
    db.add(price)
    return price, True


def upsert_sale_pet(db, data: dict) -> tuple[SalePet, bool]:
    existing = db.scalar(
        select(SalePet).where(SalePet.name == data["name"], SalePet.species == data["species"])
    )
    if existing:
        return existing, False
    sale_pet = SalePet(**data)
    db.add(sale_pet)
    return sale_pet, True


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed PetCare demo data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete all rows in doctor/service_price/sale_pet tables before seeding.",
    )
    args = parser.parse_args()

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        if args.reset:
            db.query(Doctor).delete()
            db.query(ServicePrice).delete()
            db.query(SalePet).delete()
            db.commit()
            print("[reset] cleared doctor / service_price / sale_pet tables")

        doctor_added = service_added = pet_added = 0
        for data in DOCTORS:
            _, created = upsert_doctor(db, data)
            doctor_added += int(created)
        for data in SERVICE_PRICES:
            _, created = upsert_service_price(db, data)
            service_added += int(created)
        for data in SALE_PETS:
            _, created = upsert_sale_pet(db, data)
            pet_added += int(created)

        db.commit()

    print(f"[seed] doctors inserted: {doctor_added} (skipped existing: {len(DOCTORS) - doctor_added})")
    print(
        f"[seed] service prices inserted: {service_added} "
        f"(skipped existing: {len(SERVICE_PRICES) - service_added})"
    )
    print(f"[seed] sale pets inserted: {pet_added} (skipped existing: {len(SALE_PETS) - pet_added})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
