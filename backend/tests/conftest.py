"""
Shared pytest fixtures. Tests run against the SAME Postgres+pgvector
instance as the rest of this project (no sqlite/mocking of the DB layer --
UUID and pgvector column types don't behave the same on sqlite, so a real
Postgres connection is what actually catches the bugs, as sections above
in this build demonstrated firsthand).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database.seed import run_seed
from app.database.session import Base, SessionLocal, engine
from app.main import app
from app.models import Incident, Machine
from app.rag.ingest import ingest_all


@pytest.fixture(scope="session", autouse=True)
def seeded_database():
    """Seed once per test session -- individual tests read this fixed dataset."""
    run_seed(n_machines=10, weeks=4, incident_machine_fraction=0.6)
    ingest_all()
    yield
    # leave the DB populated after the run; tests are read-mostly


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_machine(db):
    return db.execute(select(Machine).where(Machine.machine_code == "M-101")).scalar_one()


@pytest.fixture
def sample_incident(db, sample_machine):
    return db.execute(select(Incident).where(Incident.machine_id == sample_machine.id)).scalars().first()
