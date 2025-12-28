import pytest
from httpx import AsyncClient, ASGITransport
from main import app
import uuid

BASE_URL = "http://test"

# созданиеклиента для каждого теста
@pytest.fixture
async def ac():
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL) as c:
        yield c

@pytest.mark.asyncio
async def test_read_ping(ac):
    response = await ac.get("/ping_server")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "message": "Server is running!"}

@pytest.mark.asyncio
async def test_register_flow(ac):
    #генерация уникального емаил
    random_email = f"user_{uuid.uuid4()}@example.com"
    password = "testpassword"

    #рег
    reg_response = await ac.post("/register", json={"email": random_email, "password": password})
    assert reg_response.status_code == 200
    data = reg_response.json()
    assert data["email"] == random_email

    # логин(с токеном)
    login_response = await ac.post("/token", data={"username": random_email, "password": password})
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}

    # создание задачи
    task_response = await ac.post("/tasks/", json={"title": "Test Task via Pytest"}, headers=headers)
    assert task_response.status_code == 200
    assert task_response.json()["title"] == "Test Task via Pytest"

    # просмотр задач
    list_response = await ac.get("/tasks/", headers=headers)
    assert list_response.status_code == 200
    assert len(list_response.json()) > 0