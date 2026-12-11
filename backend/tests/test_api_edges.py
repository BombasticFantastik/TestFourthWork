"""Дополнительные интеграционные тесты API (NFR-02, NFR-04, RLR-01, RLR-02)."""
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import settings
from tests.conftest import TEST_PASSWORD

pytestmark = pytest.mark.integration


def _register_and_login(client, email, password=TEST_PASSWORD):
    client.post("/api/v1/auth/register", json={"email": email, "password": password})
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_subscription(client, headers, **overrides):
    payload = {
        "title": "Netflix",
        "amount": 10.0,
        "period": "month",
        "start_date": "2026-01-01",
    }
    payload.update(overrides)
    return client.post("/api/v1/subscriptions", headers=headers, json=payload)


@pytest.mark.parametrize("amount", [0.0, -1.0])
def test_create_subscription_rejects_non_positive_amount(client, auth_headers, amount):
    response = _create_subscription(client, auth_headers, amount=amount)

    assert response.status_code == 400


def test_create_subscription_rejects_empty_title(client, auth_headers):
    response = _create_subscription(client, auth_headers, title="")

    assert response.status_code == 400


def test_create_subscription_rejects_invalid_start_date(client, auth_headers):
    response = _create_subscription(client, auth_headers, start_date="not-a-date")

    assert response.status_code == 400


def test_create_subscription_without_start_date_uses_today(client, auth_headers):
    response = client.post(
        "/api/v1/subscriptions",
        headers=auth_headers,
        json={"title": "Netflix", "amount": 10.0, "period": "month"},
    )

    assert response.status_code == 201
    assert response.json()["start_date"] == date.today().isoformat()


def test_patch_rejects_invalid_status(client, auth_headers):
    created = _create_subscription(client, auth_headers).json()

    response = client.patch(
        f"/api/v1/subscriptions/{created['id']}",
        headers=auth_headers,
        json={"status": "deleted"},
    )

    assert response.status_code == 400


def test_patch_other_user_subscription_returns_404(client, auth_headers):
    created = _create_subscription(client, auth_headers).json()
    other_headers = _register_and_login(client, "other@test.com")

    response = client.patch(
        f"/api/v1/subscriptions/{created['id']}",
        headers=other_headers,
        json={"status": "paused"},
    )

    assert response.status_code == 404


def test_delete_other_user_subscription_returns_404(client, auth_headers):
    created = _create_subscription(client, auth_headers).json()
    other_headers = _register_and_login(client, "other@test.com")

    response = client.delete(
        f"/api/v1/subscriptions/{created['id']}", headers=other_headers
    )

    assert response.status_code == 404


def test_logout_without_token_returns_401(client):
    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 401


def test_me_with_token_missing_claims_returns_401(client):
    # Валидная подпись, но нет обязательных jti/sub (RLR-01: не 500)
    token = jwt.encode(
        {"exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token"


def test_me_with_non_integer_subject_returns_401(client):
    token = jwt.encode(
        {
            "sub": "not-an-int",
            "jti": "some-jti",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token"


def test_analytics_excludes_paused_and_deleted(client, auth_headers):
    active = _create_subscription(
        client, auth_headers, title="Active", amount=100.0
    ).json()
    paused = _create_subscription(
        client, auth_headers, title="Paused", amount=200.0
    ).json()
    deleted = _create_subscription(
        client, auth_headers, title="Deleted", amount=300.0
    ).json()

    client.patch(
        f"/api/v1/subscriptions/{paused['id']}",
        headers=auth_headers,
        json={"status": "paused"},
    )
    client.delete(f"/api/v1/subscriptions/{deleted['id']}", headers=auth_headers)

    response = client.get(
        "/api/v1/analytics/expenses",
        headers=auth_headers,
        params={"date_from": "2026-01-01", "date_to": "2026-01-31"},
    )

    assert response.status_code == 200
    assert response.json()["total_expenses"] == active["amount"]


def test_openapi_and_swagger_are_available(client):
    openapi = client.get("/openapi.json")
    docs = client.get("/docs")

    assert openapi.status_code == 200
    assert docs.status_code == 200
    assert openapi.json()["info"]["title"] == "Subscription Manager API"
    assert "/api/v1/auth/login" in openapi.json()["paths"]


def test_validation_error_is_json_400(client):
    response = client.post("/api/v1/auth/register", json={})

    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/json")
    assert "detail" in response.json()
