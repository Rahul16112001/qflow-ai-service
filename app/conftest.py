#app/conftest.py

import random
import time
import pytest
import os
import tempfile
import subprocess
from sqlalchemy import create_engine, event
from app.db.engine import set_engine, dispose_engine
from app.bootstrap import create_orchestrator


@pytest.fixture(scope="session", autouse=True)
def global_seed():
    seed = int(time.time()) % (2**32)
    print(f"\n🔒 GLOBAL TEST SEED: {seed}")
    print(f"   Replay with: PYTHONPATH=. pytest --randomly-seed={seed}")
    random.seed(seed)


@pytest.fixture(scope="function")
def orchestrator():
    import app.bootstrap as bootstrap
    from app.core.context.context_provider import context_repository
    bootstrap._orchestrator = None
    instance = bootstrap.create_orchestrator()
    context_repository.reset()
    yield instance
    context_repository.reset()


@pytest.fixture(autouse=True, scope="session")
def isolated_test_database():
    fd, temp_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    temp_url = f"sqlite:///{temp_path}"
    temp_engine = create_engine(
        temp_url,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )

    @event.listens_for(temp_engine, "connect")
    def _on_connect(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    set_engine(temp_engine)

    env = os.environ.copy()
    env["DATABASE_URL"] = temp_url
    result = subprocess.run(
        ["alembic", "upgrade", "head"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"Alembic failed: {result.stderr}"

    yield

    dispose_engine()
    os.unlink(temp_path)

@pytest.fixture(autouse=True)
def global_context_reset():
    from app.core.context.context_provider import context_repository
    context_repository.reset()
    yield
    context_repository.reset()    