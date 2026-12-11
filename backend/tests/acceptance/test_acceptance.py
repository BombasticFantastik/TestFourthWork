"""Приёмочные тесты на реальном веб-сервере uvicorn (полный HTTP-стек)."""
import os
import socket
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

pytestmark = pytest.mark.acceptance

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def live_server() -> str:
    """Поднимает настоящий uvicorn и возвращает базовый URL."""
    port = _free_port()
    env = os.environ.copy()
    env["SECRET_KEY"] = "acceptance-test-secret"
    env["ACCESS_TOKEN_EXPIRE_MINUTES"] = "60"

    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 15
    try:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                stderr = process.stderr.read() if process.stderr else ""
                raise RuntimeError(f"uvicorn exited before startup:\n{stderr}")
            try:
                response = httpx.get(f"{base_url}/openapi.json", timeout=0.5)
                if response.status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("uvicorn did not start within 15 seconds")
        yield base_url
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        if process.stderr:
            process.stderr.close()


@pytest.fixture()
def client(live_server):
    with httpx.Client(base_url=live_server, timeout=5.0) as http_client:
        yield http_client


def _register_and_login(client: httpx.Client, email: str) -> dict:
    password = "password123"
    register = client.post(
        "/api/v1/auth/register", json={"email": email, "password": password}
    )
    assert register.status_code == 201, register.text

    login = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_server_serves_openapi_and_swagger(client):
    openapi = client.get("/openapi.json")
    docs = client.get("/docs")

    assert openapi.status_code == 200
    assert docs.status_code == 200
    assert "/api/v1/analytics/expenses" in openapi.json()["paths"]


def test_full_user_journey_on_live_server(client):
    email = f"acceptance-{uuid4().hex}@test.com"
    headers = _register_and_login(client, email)

    week = client.post(
        "/api/v1/subscriptions",
        headers=headers,
        json={
            "title": "Spotify",
            "amount": 100.0,
            "period": "week",
            "start_date": "2026-01-01",
        },
    )
    month = client.post(
        "/api/v1/subscriptions",
        headers=headers,
        json={
            "title": "Netflix",
            "amount": 300.0,
            "period": "month",
            "start_date": "2026-01-01",
        },
    )
    assert week.status_code == 201, week.text
    assert month.status_code == 201, month.text

    expenses = client.get(
        "/api/v1/analytics/expenses",
        headers=headers,
        params={"date_from": "2026-01-01", "date_to": "2026-01-31"},
    )
    assert expenses.status_code == 200, expenses.text
    assert expenses.json()["total_expenses"] == 800.0

    listed = client.get("/api/v1/subscriptions", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 2

    paused = client.patch(
        f"/api/v1/subscriptions/{week.json()['id']}",
        headers=headers,
        json={"status": "paused"},
    )
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"

    expenses_without_week = client.get(
        "/api/v1/analytics/expenses",
        headers=headers,
        params={"date_from": "2026-01-01", "date_to": "2026-01-31"},
    )
    assert expenses_without_week.json()["total_expenses"] == 300.0

    deleted = client.delete(
        f"/api/v1/subscriptions/{month.json()['id']}", headers=headers
    )
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "deleted"

    remaining = client.get("/api/v1/subscriptions", headers=headers).json()
    assert [item["id"] for item in remaining] == [week.json()["id"]]
    assert remaining[0]["status"] == "paused"

    logout = client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 200

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 401
    assert me.json()["detail"] == "Token revoked"


def test_access_without_token_is_rejected(client):
    assert client.get("/api/v1/subscriptions").status_code == 401
    assert (
        client.get(
            "/api/v1/analytics/expenses",
            params={"date_from": "2026-01-01", "date_to": "2026-01-31"},
        ).status_code
        == 401
    )


def test_invalid_inputs_return_400(client):
    email = f"acceptance-{uuid4().hex}@test.com"
    headers = _register_and_login(client, email)

    invalid_period = client.post(
        "/api/v1/subscriptions",
        headers=headers,
        json={"title": "X", "amount": 10.0, "period": "day"},
    )
    assert invalid_period.status_code == 400

    invalid_range = client.get(
        "/api/v1/analytics/expenses",
        headers=headers,
        params={"date_from": "2026-02-01", "date_to": "2026-01-01"},
    )
    assert invalid_range.status_code == 400

    invalid_email = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "password123"},
    )
    assert invalid_email.status_code == 400
