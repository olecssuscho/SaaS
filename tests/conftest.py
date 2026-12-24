from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import NullPool
from database import Base
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import create_engine, delete, insert, select, update
from depends import get_db
from lim import limiter
from main import app
import models

TEST_DATABASE_URL_ASYNC = (
    "postgresql+asyncpg://postgres:123qwe@localhost:5432/SaaS_DB_Test"
)
TEST_DATABASE_URL_SYNC = (
    "postgresql+psycopg2://postgres:123qwe@localhost:5432/SaaS_DB_Test"
)

async_engine = create_async_engine(TEST_DATABASE_URL_ASYNC, poolclass=NullPool)
Async_Session = async_sessionmaker(async_engine,expire_on_commit=False)

sync_engine = create_engine(TEST_DATABASE_URL_SYNC)


async def override_db():
    async with Async_Session() as db:
        yield db


@pytest.fixture(scope="session", autouse=True)
def prepare_tables():
    now = datetime.now(timezone.utc)
    Base.metadata.drop_all(bind=sync_engine)
    Base.metadata.create_all(bind=sync_engine)
    with sync_engine.begin() as conn:
        conn.execute(
            insert(models.PlanDB).values(
                name="Free",
                price_cents=0,
                max_links=50,
                max_clicks_per_month=1000,
                max_members=1,
                analytics_retention_days=30,
                allow_custom_domain=False,
                allow_api=False,
                is_active=True,
                period_days=None,
                created_at=now,
            )
        )
        conn.execute(
            insert(models.PlanDB).values(
                name="Pro",
                price_cents=900,
                max_links=1000,
                max_clicks_per_month=50000,
                max_members=5,
                analytics_retention_days=365,
                allow_custom_domain=True,
                allow_api=True,
                is_active=True,
                period_days=365,
                created_at=now,
            )
        )
        # add Status for test DB
        conn.execute(
            insert(models.StatusDB).values(
                name="active", description="Subscription is active"
            )
        )
        conn.execute(
            insert(models.StatusDB).values(name="trial", description="Trial period")
        )
        conn.execute(
            insert(models.StatusDB).values(
                name="past_due", description="Payment failed, grace period"
            )
        )
        conn.execute(
            insert(models.StatusDB).values(
                name="canceled", description="Canceled, active until periodend"
            )
        )
        conn.execute(
            insert(models.StatusDB).values(
                name="expired", description="Period ended, free limits apply"
            )
        )
    yield
    Base.metadata.drop_all(bind=sync_engine)


KEEP_TABLE = [models.PlanDB.__table__, models.StatusDB.__table__]


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with sync_engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table not in KEEP_TABLE:
                conn.execute(table.delete())


@pytest.fixture(scope="session")
def client():
    limiter.enabled = False
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as c:
        yield c


# simple user
@pytest.fixture(autouse=True)
def create_user(client):
    # now it will be one but futher at least 3
    client.post(
        "/user/register",
        json={"email": "owner@test.com", "password": "Mass#12345", "fullname": "Owner"},
    )
    client.post(
        "/user/register",
        json={
            "email": "editor@test.com",
            "password": "Mass#12345",
            "fullname": "Editor",
        },
    )
    client.post(
        "/user/register",
        json={
            "email": "member@test.com",
            "password": "Mass#12345",
            "fullname": "Member",
        },
    )

    owner = client.post(
        "/user/login", data={"username": "owner@test.com", "password": "Mass#12345"}
    )
    editor = client.post(
        "/user/login", data={"username": "editor@test.com", "password": "Mass#12345"}
    )
    member = client.post(
        "/user/login", data={"username": "member@test.com", "password": "Mass#12345"}
    )

    owner_token = owner.json()["access_token"]
    editor_token = editor.json()["access_token"]
    member_token = member.json()["access_token"]

    return {
        "owner_token": owner_token,
        "editor_token": editor_token,
        "member_token": member_token,
    }


# admin
@pytest.fixture()
def create_admin(client):
    client.post(
        "/user/register",
        json={"email": "admin@test.com", "password": "Mass#12345", "fullname": "Admin"},
    )

    with sync_engine.begin() as conn:
        conn.execute(
            update(models.UserDB)
            .where(models.UserDB.email == "admin@test.com")
            .values(global_role="admin")
        )

    admin = client.post(
        "/user/login", data={"username": "admin@test.com", "password": "Mass#12345"}
    )

    admin_token = admin.json()["access_token"]

    return {"admin_token": admin_token}


@pytest.fixture()
def add_tenants():
    with sync_engine.begin() as conn:
        active = conn.execute(
            select(models.StatusDB.id).where(models.StatusDB.name == "active")
        ).scalar_one()
        trial = conn.execute(
            select(models.StatusDB.id).where(models.StatusDB.name == "trial")
        ).scalar_one()
        expired = conn.execute(
            select(models.StatusDB.id).where(models.StatusDB.name == "expired")
        ).scalar_one()
        pro = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Pro")
        ).scalar_one()
        free = conn.execute(
            select(models.PlanDB.id).where(models.PlanDB.name == "Free")
        ).scalar_one()
        conn.execute(
            insert(models.TenantDB).values(
                name="Acme Corp", plane_id=free, subscription_status=active
            )
        )
        conn.execute(
            insert(models.TenantDB).values(
                name="Acme_Labs", plane_id=pro, subscription_status=active
            )
        )
        conn.execute(
            insert(models.TenantDB).values(
                name="Beta Inc", plane_id=pro, subscription_status=expired
            )
        )
        conn.execute(
            insert(models.TenantDB).values(
                name="Gamma", plane_id=free, subscription_status=trial
            )
        )
        conn.execute(
            insert(models.TenantDB).values(
                name="Delta 50%", plane_id=free, subscription_status=active
            )
        )
