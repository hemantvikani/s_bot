from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config.settings import get_settings

settings = get_settings()
DATABASE_URL = settings.resolved_database_url

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def create_tables() -> None:
    from app.models.user import (  # noqa: F401
        AgentWorkflowEvent,
        BranchUser,
        ChatFeedback,
        ChatHit,
        User,
        UserSession,
    )

    Base.metadata.create_all(bind=engine)


def seed_branch_users() -> int:
    from datetime import date, datetime, timedelta, timezone
    from pathlib import Path

    import pandas as pd

    from app.core.auth import get_password_hash
    from app.models.user import BranchUser, User

    excel_path = Path(__file__).resolve().parents[2] / "data" / "Users_data.xlsx"
    if not excel_path.exists():
        return 0

    frame = pd.read_excel(excel_path, dtype={"BRANCH_CODE": str})
    required_columns = {"BRANCH_CODE", "BRANCH_NAME", "CITY_NAME", "ZONE_NAME"}
    if not required_columns.issubset(set(frame.columns)):
        return 0

    frame = frame.drop_duplicates(subset=["BRANCH_CODE"], keep="last")

    db = SessionLocal()
    try:
        seeded = 0
        branch_user_index = 0
        for row in frame.to_dict(orient="records"):
            raw_code = row["BRANCH_CODE"]
            if pd.isna(raw_code):
                continue
            if isinstance(raw_code, float) and raw_code.is_integer():
                branch_code = str(int(raw_code))
            else:
                branch_code = str(raw_code).strip()
            if not branch_code:
                continue

            branch_name = str(row["BRANCH_NAME"]).strip() if not pd.isna(row["BRANCH_NAME"]) else ""
            city_name = str(row["CITY_NAME"]).strip() if not pd.isna(row["CITY_NAME"]) else None
            zone_name = str(row["ZONE_NAME"]).strip() if not pd.isna(row["ZONE_NAME"]) else None
            password = f"{branch_code}@@"
            created_at = datetime(2026, 9, 10, tzinfo=timezone.utc) + timedelta(
                days=branch_user_index % 6
            )

            branch_user = db.query(BranchUser).filter(BranchUser.branch_code == branch_code).first()
            if branch_user is None:
                db.add(
                    BranchUser(
                        branch_code=branch_code,
                        username=branch_code,
                        hashed_password=get_password_hash(password),
                        branch_name=branch_name,
                        city_name=city_name,
                        zone_name=zone_name,
                        created_at=created_at,
                    )
                )
                seeded += 1
            else:
                branch_user.username = branch_code
                branch_user.branch_name = branch_name
                branch_user.city_name = city_name
                branch_user.zone_name = zone_name
                branch_user.created_at = created_at

            branch_user_index += 1
            user = db.query(User).filter(User.username == branch_code).first()
            if user is None:
                db.add(
                    User(
                        username=branch_code,
                        email=f"{branch_code}@branch.local",
                        full_name=branch_name or branch_code,
                        date_of_birth=date(2000, 1, 1),
                        hashed_password=get_password_hash(password),
                        must_change_password=False,
                        is_admin=False,
                    )
                )
                seeded += 1

        db.commit()
        return seeded
    finally:
        db.close()
