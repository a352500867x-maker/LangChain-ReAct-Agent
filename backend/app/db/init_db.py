from datetime import date

from app.core.security import hash_password
from app.db.models import Device, UsageRecord, User
from app.db.session import Base, SessionLocal, engine
from sqlalchemy import select


def init_database() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == "admin@robocare.ai")):
            return
        admin = User(
            email="admin@robocare.ai",
            display_name="知识库管理员",
            password_hash=hash_password("Admin123!"),
            role="admin",
        )
        demo = User(
            email="demo@robocare.ai",
            display_name="演示用户",
            password_hash=hash_password("Demo123!"),
            role="user",
        )
        db.add_all([admin, demo])
        db.flush()
        device = Device(
            user_id=demo.id,
            serial_number="RC-2026-DEMO-001",
            model_name="RoboCare S9 Max",
            nickname="小智",
        )
        db.add(device)
        db.flush()
        db.add(
            UsageRecord(
                device_id=device.id,
                record_month=date(2026, 7, 1),
                clean_count=24,
                area_sqm=1860.5,
                duration_minutes=932,
                consumable_health=68,
            )
        )
        db.commit()


if __name__ == "__main__":
    init_database()
