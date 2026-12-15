import hashlib
import hmac
import json
import time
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


def _signed_headers(method: str, path: str, body_dict: dict, creds: dict):
    body_bytes = json.dumps(body_dict).encode("utf-8")
    ts = str(int(time.time()))
    body_sha = hashlib.sha256(body_bytes).hexdigest()
    canonical = f"{method.upper()}{path}{ts}{body_sha}"
    sig = hmac.new(creds["signing_secret"].encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    return {
        "Authorization": f"Bearer {creds['access_token']}",
        "X-Device-UID": creds["device_uid"],
        "X-Timestamp": ts,
        "X-Signature": sig,
        "Content-Type": "application/json",
    }, body_bytes


def test_agent_pairing_hmac_printer_sync_and_isolation(client):
    store_a = _create_store(client, "a@test.com", "shop-a", "Shop A")
    store_b = _create_store(client, "b@test.com", "shop-b", "Shop B")
    headers_a = {"Authorization": f"Bearer {store_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {store_b['access_token']}"}

    # Generate pairing token for Store A
    pair_resp = client.post("/api/v1/store/agents/pairing-token", headers=headers_a)
    assert pair_resp.status_code == 201
    pairing_code = pair_resp.get_json()["data"]["pairing_code"]

    # Register Agent
    reg_resp = client.post(
        "/api/v1/agent/register",
        json={
            "pairing_code": pairing_code,
            "device_uid": "11111111-2222-3333-4444-555555555555",
            "hostname": "SHOP-A-PC",
            "os_version": "Windows 11",
            "agent_version": "0.3.0",
        },
    )
    assert reg_resp.status_code == 201
    creds = reg_resp.get_json()["data"]

    # Reusing same pairing code fails
    reuse_resp = client.post(
        "/api/v1/agent/register",
        json={
            "pairing_code": pairing_code,
            "device_uid": "99999999-2222-3333-4444-555555555555",
            "hostname": "OTHER-PC",
        },
    )
    assert reuse_resp.status_code == 401

    # Sync discovered printers (including capabilities)
    sync_body = {
        "printers": [
            {
                "physical_name": "Microsoft Print to PDF",
                "connection_status": "online",
                "supports_color": True,
                "supports_duplex": False,
                "supports_borderless": False,
                "supported_paper_sizes": ["A4", "LETTER"],
                "supported_resolutions": ["600x600dpi"],
                "hardware_density_supported": False,
            }
        ]
    }
    sync_headers, sync_bytes = _signed_headers("POST", "/api/v1/agent/printers/sync", sync_body, creds)
    sync_resp = client.post("/api/v1/agent/printers/sync", data=sync_bytes, headers=sync_headers)
    assert sync_resp.status_code == 200
    printers = sync_resp.get_json()["data"]
    assert len(printers) == 1
    printer_id = printers[0]["id"]

    # Tampered HMAC signature is rejected
    bad_headers = dict(sync_headers)
    bad_headers["X-Signature"] = "0" * 64
    assert client.post("/api/v1/agent/printers/sync", data=sync_bytes, headers=bad_headers).status_code == 401

    # Store A sees the printer; Store B does NOT
    assert len(client.get("/api/v1/store/printers", headers=headers_a).get_json()["data"]) == 1
    assert len(client.get("/api/v1/store/printers", headers=headers_b).get_json()["data"]) == 0

    # Store A updates printer config; unsupported duplex is clamped to 'single'
    cfg_resp = client.put(
        f"/api/v1/store/printers/{printer_id}/config",
        headers=headers_a,
        json={
            "display_name": "Counter PDF Printer",
            "category": "colour_laser",
            "priority": 10,
            "is_default": True,
            "is_enabled": True,
            "default_paper_size": "A4",
            "default_orientation": "portrait",
            "default_color_mode": "color",
            "default_duplex_mode": "long_edge",
            "default_quality": "high",
            "density_mode": "dark",
            "toner_save": True,
        },
    )
    assert cfg_resp.status_code == 200
    assert cfg_resp.get_json()["data"]["configuration"]["default_duplex_mode"] == "single"

    # Revoking agent immediately blocks subsequent heartbeats
    rev_resp = client.post(f"/api/v1/store/agents/{creds['agent_id']}/revoke", headers=headers_a)
    assert rev_resp.status_code == 200

    hb_body = {"printers": []}
    hb_headers, hb_bytes = _signed_headers("POST", "/api/v1/agent/heartbeat", hb_body, creds)
    assert client.post("/api/v1/agent/heartbeat", data=hb_bytes, headers=hb_headers).status_code == 401
