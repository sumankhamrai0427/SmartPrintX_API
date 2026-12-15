import pytest
from app import create_app
from app_config import TestConfig
from config.database import seed_reference_data
from config.extensions import db


@pytest.fixture()
def client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        seed_reference_data()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _create_store(client, email, slug, name):
    resp = client.post(
        "/api/v1/auth/register-store",
        json={
            "full_name": f"{name} Owner",
            "email": email,
            "phone": "9876543210",
            "password": "StrongPassword123!",
            "store_name": name,
            "store_slug": slug,
        },
    )
    assert resp.status_code == 201
    return resp.get_json()["data"]


def test_store_profile_and_settings(client):
    store_a = _create_store(client, "a@test.com", "shop-a", "Shop A")
    headers = {"Authorization": f"Bearer {store_a['access_token']}"}

    prof = client.get("/api/v1/store/profile", headers=headers)
    assert prof.status_code == 200
    assert prof.get_json()["data"]["slug"] == "shop-a"

    upd = client.put(
        "/api/v1/store/profile",
        headers=headers,
        json={
            "name": "Smart Computer Updated",
            "email": "a@test.com",
            "phone": "9999999999",
            "address": "Kolkata",
            "gst_number": "19ABCDE1234F1Z5",
        },
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["name"] == "Smart Computer Updated"

    s_upd = client.put(
        "/api/v1/store/settings",
        headers=headers,
        json={
            "allow_cash_payment": True,
            "allow_online_payment": False,
            "allow_customer_printer_selection": True,
            "auto_approve_paid_orders": False,
            "retention_hours": 48,
        },
    )
    assert s_upd.status_code == 200
    assert s_upd.get_json()["data"]["retention_hours"] == 48


def test_staff_and_cross_store_isolation(client):
    store_a = _create_store(client, "a@test.com", "shop-a", "Shop A")
    store_b = _create_store(client, "b@test.com", "shop-b", "Shop B")
    headers_a = {"Authorization": f"Bearer {store_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {store_b['access_token']}"}

    # Store A creates a cashier
    staff_resp = client.post(
        "/api/v1/store/staff",
        headers=headers_a,
        json={
            "full_name": "Cashier One",
            "email": "cashier@shopa.test",
            "phone": "9111111111",
            "password": "CashierPass123!",
            "role_code": "cashier",
        },
    )
    assert staff_resp.status_code == 201
    member_id = staff_resp.get_json()["data"]["id"]

    # Store B CANNOT modify Store A's staff member
    cross = client.patch(
        f"/api/v1/store/staff/{member_id}/permissions",
        headers=headers_b,
        json={"is_active": False},
    )
    assert cross.status_code == 404

    # Store A grants cashier 'reports.view'
    perm_upd = client.patch(
        f"/api/v1/store/staff/{member_id}/permissions",
        headers=headers_a,
        json={"custom_permissions": {"reports.view": True}},
    )
    assert perm_upd.status_code == 200
    assert "reports.view" in perm_upd.get_json()["data"]["effective_permissions"]


def test_qr_lifecycle_download_and_public_scan(client):
    store_a = _create_store(client, "a@test.com", "shop-a", "Shop A")
    store_b = _create_store(client, "b@test.com", "shop-b", "Shop B")
    headers_a = {"Authorization": f"Bearer {store_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {store_b['access_token']}"}

    qrs = client.get("/api/v1/store/qr", headers=headers_a).get_json()["data"]
    assert len(qrs) == 1
    first_qr = qrs[0]

    # Store B cannot toggle or download Store A's QR
    assert client.patch(f"/api/v1/store/qr/{first_qr['id']}/toggle", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/store/qr/{first_qr['id']}/download?format=svg", headers=headers_b).status_code == 404

    # Download SVG and PNG
    svg_resp = client.get(f"/api/v1/store/qr/{first_qr['id']}/download?format=svg", headers=headers_a)
    assert svg_resp.status_code == 200
    assert b"<svg" in svg_resp.data

    png_resp = client.get(f"/api/v1/store/qr/{first_qr['id']}/download?format=png", headers=headers_a)
    assert png_resp.status_code == 200
    assert png_resp.data[:4] == b"\x89PNG"

    # Public QR scan without login increments scan_count
    pub = client.get(f"/api/v1/public/stores/shop-a?qr={first_qr['qr_token']}")
    assert pub.status_code == 200
    assert pub.get_json()["data"]["store"]["name"] == "Shop A"

    qrs_after = client.get("/api/v1/store/qr", headers=headers_a).get_json()["data"]
    assert qrs_after[0]["scan_count"] == 1

    # Regenerate deactivates old QR and creates new active QR
    regen = client.post("/api/v1/store/qr/regenerate", headers=headers_a)
    assert regen.status_code == 201
    new_qr = regen.get_json()["data"]
    assert new_qr["qr_token"] != first_qr["qr_token"]

    # Old QR token is now rejected
    old_scan = client.get(f"/api/v1/public/stores/shop-a?qr={first_qr['qr_token']}")
    assert old_scan.status_code == 404
