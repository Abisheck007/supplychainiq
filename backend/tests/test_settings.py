from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.middleware.auth_middleware import get_current_user
from app.api.v1.settings import router


ADMIN_USER = {
    "user_id": "6ab26eca3dd91c52e42d46b1",
    "email": "admin@supplychainiq.com",
    "full_name": "SupplyChainIQ Administrator",
    "tenant_id": "default-tenant",
    "role": "admin",
}


VIEWER_USER = {
    "user_id": "6ab26eca3dd91c52e42d46b2",
    "email": "viewer@supplychainiq.com",
    "full_name": "SupplyChainIQ Viewer",
    "tenant_id": "default-tenant",
    "role": "viewer",
}


def make_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    return app


def override_user(user: dict) -> dict:
    def _user() -> dict:
        return user

    return _user


def test_get_settings_returns_general_configuration():
    app = make_app()
    app.dependency_overrides[get_current_user] = override_user(ADMIN_USER)

    with TestClient(app) as client:
        response = client.get("/api/v1/settings")

        assert response.status_code == 200
        data = response.json()

        assert data["app_name"] == "SupplyChainIQ"
        assert data["app_env"] == "development"
        assert data["debug"] is True
        assert data["api_v1_prefix"] == "/api/v1"
        assert data["access_token_expire_minutes"] == 60
        assert data["jwt_algorithm"] == "HS256"
        assert data["mongo_db_name"] == "supplychain"
        assert data["admin"]["email"] == "admin@supplychainiq.com"
        assert data["admin"]["tenant_id"] == "default-tenant"

        # Security: never expose internal secrets in the response.
        assert "jwt_secret_key" not in data
        assert "admin_password" not in data


def test_get_settings_denies_viewer_role():
    app = make_app()
    app.dependency_overrides[get_current_user] = override_user(VIEWER_USER)

    with TestClient(app) as client:
        response = client.get("/api/v1/settings")

        assert response.status_code == 403


def test_change_password_rejects_short_new_password():
    app = make_app()
    app.dependency_overrides[get_current_user] = override_user(ADMIN_USER)

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/settings/change-password",
            json={
                "current_password": "old-password",
                "new_password": "short",
            },
        )

        assert response.status_code == 422
