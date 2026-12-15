import pytest
from app import create_app
from app_config import TestConfig
from config.database import seed_reference_data
from config.extensions import db
from models.role import Role
from models.user import User
from models.user_role import UserRole
from utils.security import hash_password


@pytest.fixture()
def client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        seed_reference_data()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _register_sample_store(client, email="owner@smartprintx.test", slug="smart-computer"):
    return client.post(
        "/api/v1/auth/register-store",
        json={
            "full_name": "Suman Owner",
            "email": email,
            "phone": "9876543210",
            "password": "StrongPassword123!",
            "store_name": "Smart Computer & Photography",
            "store_slug": slug,
            "store_address": "Main Road",
        },
    )


def test_health_endpoint(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["success"] is True
    assert body["data"]["database"] == "ok"


def test_register_store_and_duplicate_checks(client):
    resp = _register_sample_store(client)
    assert resp.status_code == 201
    data = resp.get_json()["data"]
    assert data["user"]["role"] == "store_owner"
    assert data["store"]["slug"] == "smart-computer"
    assert "store.manage" in data["user"]["permissions"]

    dup_email = _register_sample_store(client, email="owner@smartprintx.test", slug="other-slug")
    assert dup_email.status_code == 409

    dup_slug = _register_sample_store(client, email="other@smartprintx.test", slug="smart-computer")
    assert dup_slug.status_code == 409


def test_login_me_refresh_rotation_and_logout(client):
    _register_sample_store(client)

    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@smartprintx.test", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@smartprintx.test", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.get_json()["data"]

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["data"]["store_id"] == tokens["user"]["store_id"]

    # Refresh token rotation
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_resp.status_code == 200
    new_tokens = refresh_resp.get_json()["data"]
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    # Old refresh token cannot be replayed
    replay_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert replay_resp.status_code == 401

    # Logout revokes new refresh token
    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout_resp.status_code == 200

    after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert after_logout.status_code == 401


def test_role_enforcement_store_vs_super_admin(client):
    reg = _register_sample_store(client).get_json()["data"]
    owner_headers = {"Authorization": f"Bearer {reg['access_token']}"}

    assert client.get("/api/v1/store/ping", headers=owner_headers).status_code == 200
    assert client.get("/api/v1/super-admin/ping", headers=owner_headers).status_code == 403

    # Create super_admin directly in DB
    sa_user = User(
        email="super@smartprintx.test",
        password_hash=hash_password("SuperPass123!"),
        full_name="Platform Owner",
        is_active=True,
    )
    db.session.add(sa_user)
    db.session.flush()
    sa_role = Role.query.filter_by(code="super_admin").first()
    db.session.add(UserRole(user_id=sa_user.id, role_id=sa_role.id, store_id=None))
    db.session.commit()

    sa_login = client.post(
        "/api/v1/auth/login",
        json={"email": "super@smartprintx.test", "password": "SuperPass123!"},
    ).get_json()["data"]
    sa_headers = {"Authorization": f"Bearer {sa_login['access_token']}"}

    assert client.get("/api/v1/super-admin/ping", headers=sa_headers).status_code == 200
    assert client.get("/api/v1/store/ping", headers=sa_headers).status_code == 403
