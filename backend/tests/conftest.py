import asyncio
import os

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database.session import Base, get_db
from app.main import app
from app import models  # noqa: F401 - ensures all models are registered with Base metadata
from app.services import embedding_service as embedding_module

TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_cogniscope.db"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    future=True,
    echo=False,
    connect_args={"check_same_thread": False}
)
TestingSessionLocal = async_sessionmaker(
    test_engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def override_get_db():
    async with TestingSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


class _InMemoryEmbeddingStore:
    def __init__(self):
        self._chunks = {}

    def add_chunks(self, document_id: int, chunks):
        self._chunks.setdefault(document_id, []).extend(chunks)

    def delete_document(self, document_id: int):
        self._chunks.pop(document_id, None)


def _make_dummy_embedding_service():
    class DummyEmbeddingService:
        def __init__(self):
            self._store = _InMemoryEmbeddingStore()

        def generate_embedding(self, text):
            return [0.0, 0.0, 0.0]

        def generate_embeddings_batch(self, texts):
            return [[0.0, 0.0, 0.0] for _ in texts]

        def store_embeddings(self, document_id, chunks):
            self._store.add_chunks(document_id, chunks)
            return None

        def search_similar(self, query_text, project_id, match_threshold=0.5, match_count=5):
            # Tests don't assert on retrieval today, so return empty Supabase-style results
            return []

        def delete_embeddings_for_document(self, document_id):
            self._store.delete_document(document_id)

    return DummyEmbeddingService()


embedding_module.embedding_service = _make_dummy_embedding_service()


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session", autouse=True)
async def prepare_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    await test_engine.dispose()
    db_path = TEST_DATABASE_URL.split("///")[-1]
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest_asyncio.fixture(autouse=True)
async def reset_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(app=app, base_url="http://testserver") as client:
        yield client
