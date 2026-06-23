import pytest
import unittest.mock as mock

# Мокаємо Redis та FastAPILimiter перед імпортом main та app для запобігання підключенню до реального Redis під час тестів
import redis.asyncio as redis
import fastapi_limiter
from fastapi_limiter.depends import RateLimiter

mock_redis_instance = mock.AsyncMock()

async def mock_redis_builder(*args, **kwargs):
    return mock_redis_instance

redis.Redis = mock.Mock(side_effect=mock_redis_builder)
fastapi_limiter.FastAPILimiter.init = mock.AsyncMock()

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from database import Base, get_db
from main import app
import models
from auth_service import auth_service

# Використовуємо локальний файл SQLite для стабільного з'єднання між сесіями
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="module")
def db_session():
    """
    Фікстура для створення сесії тестової бази даних.
    """
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        import os
        try:
            os.remove("./test.db")
        except OSError:
            pass

@pytest.fixture(scope="module")
def client(db_session):
    """
    Фікстура для створення тестового клієнта FastAPI з підміною залежності get_db.
    """
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
            
    def dummy_limiter():
        pass

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[RateLimiter] = dummy_limiter
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()

@pytest.fixture(scope="module", autouse=True)
def mock_redis():
    """
    Автоматична фікстура для підміни клієнта Redis в auth_service на мок.
    """
    mock_client = mock.AsyncMock()
    mock_client.get.return_value = None
    mock_client.set.return_value = True
    mock_client.delete.return_value = True
    
    with mock.patch.object(auth_service, "redis_client", mock_client):
        yield mock_client
