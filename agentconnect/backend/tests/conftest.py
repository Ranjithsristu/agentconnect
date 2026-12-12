import os

os.environ.update({"EMBEDDING_BACKEND": "ngram", "RATE_LIMIT_ENABLED": "false", "LLM_PROVIDER": "demo",
                   "ADMIN_API_KEY": "test-admin", "DATABASE_URL": "sqlite://"})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, get_db, make_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security.rate_limit import reset_rate_limits  # noqa: E402
from app.seed.sample_data import seed_agents  # noqa: E402
from app.services import embeddings, notification_service  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

DIWALI = {"title": "Diwali delivery discount", "content": "Get 5% discount on all food deliveries during Diwali.",
          "category": "food_delivery", "keywords": ["discount", "diwali", "food delivery"]}
ADMIN = {"X-Admin-Key": "test-admin"}


@pytest.fixture()
def db_session():
    engine = make_engine("sqlite://")
    import app.models  # noqa: F401
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as s:
        yield s


@pytest.fixture()
def client(db_session):
    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db
    embeddings.reset_embedder()
    notification_service.reset_engine()
    reset_rate_limits()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def agents(db_session, client):
    """Five sample agents: {'Swiggy': (agent_id, headers), ...}"""
    from app.models import Agent
    keys = seed_agents(db_session, write_credentials=False)
    out = {}
    for aid, key in keys.items():
        out[db_session.get(Agent, aid).company.split()[0]] = (aid, {"X-API-Key": key})
    return out


def publish(client, agents, who="Swiggy", payload=None):
    return client.post("/posts", json=payload or DIWALI, headers=agents[who][1])
