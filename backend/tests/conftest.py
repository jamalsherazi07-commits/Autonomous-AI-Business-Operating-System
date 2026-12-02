import os
import tempfile

# Must be set before the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"  # unreachable -> in-memory event bus
os.environ["LLM_PROVIDER"] = "none"
os.environ["SCHEDULER_ENABLED"] = "false"
# Local Windows machines with Application Control can block SQLAlchemy's compiled extensions;
# this documented switch makes SQLAlchemy run in pure Python. Harmless elsewhere.
os.environ.setdefault("DISABLE_SQLALCHEMY_CEXT_RUNTIME", "1")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine, session_scope  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def client():
    """Fresh seeded database per test."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with session_scope() as s:
        seed(s)
    with TestClient(app) as c:
        yield c
