import hashlib
import hmac
import io
import json
import os
import time
from datetime import datetime, timedelta, timezone
import fitz
import pytest
from app import create_app
from app_config import TestConfig
from config.database import seed_reference_data
from config.extensions import db
from models.payment import Payment
from models.print_order import PrintOrder
from models.role import Role
from models.uploaded_file import UploadedFile
from models.user import User
from models.user_role import UserRole
from utils.security import hash_password


@pytest.fixture()
def client(tmp_path):
    class LocalTestConfig(TestConfig):
        LOCAL_STORAGE_PATH = str(tmp_path / "private_storage")

    app = create_app(LocalTestConfig)
    with app.app_context():
        db.create_all()
        seed_reference_data()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _make_pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "SmartPrintX End-to-End Print")
    data = doc.tobytes()
    doc.close()
    return data


def _signed_headers(method: str, path: str, body_dict: dict | None, creds: dict):
    body_bytes = b"" if body_dict is None else json.dumps(body_dict).encode("utf-8")
    ts = str(int(time.time()))
    body_sha = hashlib.sha256(body_bytes).hexdigest()
    canonical = f"{method.upper()}{path}{ts}{body_sha}"
    sig = hmac.new(creds["signing_secret"].encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    headers = {
        "Authorization": f"Bearer {creds['access_token']}",
        "X-Device-UID": creds["device_uid"],
        "X-Timestamp": ts,
        "X-Signature": sig,
    }
    if body_dict is not None:
        headers["Content-Type"] = "application/json"
    return headers, body_bytes


def _setup_store_and_agent(client):
    reg = client.post(
        "/api/v1/auth/register-store",
        json={
            "full_name": "Owner",
            "email": "owner@shop.test",
            "phone": "9876543210",
            "password": "StrongPassword123!",
            "store_name": "Smart Computer",
            "store_slug": "smart-computer",
        },
    ).get_json()["data"]
    h_admin = {"Authorization": f"Bearer {reg['access_token']}"}

    pair_code = client.post("/api/v1/store/agents/pairing-token", headers=h_admin).get_json()["data"]["pairing_code"]
    creds = client.post(
        "/api/v1/agent/register",
        json={
            "pairing_code": pair_code,
            "device_uid": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            "hostname": "SHOP-PC",
        },
    ).get_json()["data"]

    sync_body = {
        "printers": [
            {
                "physical_name": "Microsoft Print to PDF",
                "connection_status": "online",
                "supports_color": True,
                "supports_duplex": True,
                "supported_paper_sizes": ["A4"],
                "supported_resolutions": ["600x600dpi"],
            }
        ]
    }
    sh, sb = _signed_headers("POST", "/api/v1/agent/printers/sync", sync_body, creds)
    client.post("/api/v1/agent/printers/sync", data=sb, headers=sh)
    return reg, h_admin, creds


def test_full_cash_order_agent_print_and_reprint(client):
    _, h_admin, creds = _setup_store_and_agent(client)

    # Customer uploads & orders without login
    up = client.post(
        "/api/v1/public/stores/smart-computer/upload",
        data={"file": (io.BytesIO(_make_pdf_bytes()), "invoice.pdf")},
        content_type="multipart/form-data",
    ).get_json()["data"]

    order = client.post(
        "/api/v1/public/stores/smart-computer/orders",
        json={
            "customer_name": "Walk-in",
            "payment_method": "cash",
            "items": [{"file_id": up["file_id"], "upload_token": up["upload_token"]}],
        },
    ).get_json()["data"]

    # Confirm cash payment -> releases print job to Queued
    cash_resp = client.post(f"/api/v1/store/orders/{order['order_id']}/mark-cash-paid", headers=h_admin)
    assert cash_resp.status_code == 200

    # Agent polls job -> acquires lease
    ph, pb = _signed_headers("POST", "/api/v1/agent/jobs/poll", {}, creds)
    poll = client.post("/api/v1/agent/jobs/poll", data=pb, headers=ph).get_json()["data"]
    assert poll is not None
    job_id = poll["job_id"]

    # Second poll returns None (no duplicate lease!)
    ph2, pb2 = _signed_headers("POST", "/api/v1/agent/jobs/poll", {}, creds)
    assert client.post("/api/v1/agent/jobs/poll", data=pb2, headers=ph2).get_json()["data"] is None

    # Agent gets signed download URL & downloads PDF
    dh, _ = _signed_headers("GET", f"/api/v1/agent/jobs/{job_id}/download-url", None, creds)
    dl_url = client.get(f"/api/v1/agent/jobs/{job_id}/download-url", headers=dh).get_json()["data"]["download_path"]
    file_resp = client.get(dl_url)
    assert file_resp.status_code == 200
    assert file_resp.data.startswith(b"%PDF-")

    # State machine: Downloading -> Printing -> Completed
    for st, spooler in [("Downloading", None), ("Printing", 101), ("Completed", 101)]:
        st_body = {"status": st, "spooler_job_id": spooler}
        sh, sb = _signed_headers("POST", f"/api/v1/agent/jobs/{job_id}/status", st_body, creds)
        r = client.post(f"/api/v1/agent/jobs/{job_id}/status", data=sb, headers=sh)
        assert r.status_code == 200

    # Cannot transition Completed -> Queued directly
    bad_body = {"status": "Queued"}
    bh, bb = _signed_headers("POST", f"/api/v1/agent/jobs/{job_id}/status", bad_body, creds)
    assert client.post(f"/api/v1/agent/jobs/{job_id}/status", data=bb, headers=bh).status_code == 400

    # Authorized reprint creates a new print job
    reprint_resp = client.post(f"/api/v1/store/jobs/{job_id}/reprint", headers=h_admin)
    assert reprint_resp.status_code == 201
    assert reprint_resp.get_json()["data"]["is_reprint"] is True

    # Store report reflects paid revenue
    rep = client.get("/api/v1/store/reports/overview", headers=h_admin).get_json()["data"]
    assert rep["total_revenue"] == "2.00"


def test_razorpay_webhook_idempotency_and_refund(client, monkeypatch):
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "whsec_test_123")
    reg, h_admin, _ = _setup_store_and_agent(client)

    up = client.post(
        "/api/v1/public/stores/smart-computer/upload",
        data={"file": (io.BytesIO(_make_pdf_bytes()), "doc.pdf")},
        content_type="multipart/form-data",
    ).get_json()["data"]
    order = client.post(
        "/api/v1/public/stores/smart-computer/orders",
        json={"payment_method": "razorpay", "items": [{"file_id": up["file_id"], "upload_token": up["upload_token"]}]},
    ).get_json()["data"]

    db.session.add(
        Payment(
            store_id=reg["store"]["id"],
            order_id=order["order_id"],
            provider="razorpay",
            provider_order_id="order_rz_1",
            amount=2,
            status="created",
        )
    )
    db.session.commit()

    payload = json.dumps({
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"id": "pay_rz_1", "order_id": "order_rz_1"}}},
    }).encode("utf-8")
    sig = hmac.new(b"whsec_test_123", payload, hashlib.sha256).hexdigest()

    wh_headers = {"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": "evt_001", "Content-Type": "application/json"}
    r1 = client.post("/api/v1/webhooks/razorpay", data=payload, headers=wh_headers)
    assert r1.status_code == 200
    assert r1.get_json()["data"]["processed"] is True

    # Duplicate webhook event is safely ignored
    r2 = client.post("/api/v1/webhooks/razorpay", data=payload, headers=wh_headers)
    assert r2.status_code == 200
    assert r2.get_json()["data"]["duplicate"] is True

    # Refund works
    ref = client.post(
        f"/api/v1/store/orders/{order['order_id']}/refund",
        headers=h_admin,
        json={"reason": "Paper jam"},
    )
    assert ref.status_code == 200
    assert ref.get_json()["data"]["order_status"] == "refunded"


def test_super_admin_governance_and_retention_cleanup(client):
    reg, h_admin, _ = _setup_store_and_agent(client)
    assert client.get("/api/v1/super-admin/dashboard", headers=h_admin).status_code == 403

    sa_user = User(email="sa@smartprintx.test", password_hash=hash_password("SuperPass123!"), full_name="SA", is_active=True)
    db.session.add(sa_user)
    db.session.flush()
    sa_role = Role.query.filter_by(code="super_admin").first()
    db.session.add(UserRole(user_id=sa_user.id, role_id=sa_role.id, store_id=None))
    db.session.commit()

    sa_tok = client.post(
        "/api/v1/auth/login", json={"email": "sa@smartprintx.test", "password": "SuperPass123!"}
    ).get_json()["data"]["access_token"]
    h_sa = {"Authorization": f"Bearer {sa_tok}"}

    assert client.get("/api/v1/super-admin/dashboard", headers=h_sa).status_code == 200
    assert client.patch(
        f"/api/v1/super-admin/stores/{reg['store']['id']}/status",
        headers=h_sa,
        json={"status": "suspended"},
    ).status_code == 200

    # Expired file cleanup
    up = client.post(
        "/api/v1/public/stores/smart-computer/upload",
        data={"file": (io.BytesIO(_make_pdf_bytes()), "old.pdf")},
        content_type="multipart/form-data",
    )
    # Store was suspended, so public upload is blocked!
    assert up.status_code == 404

    # Re-activate and test cleanup
    client.patch(f"/api/v1/super-admin/stores/{reg['store']['id']}/status", headers=h_sa, json={"status": "active"})
    up_ok = client.post(
        "/api/v1/public/stores/smart-computer/upload",
        data={"file": (io.BytesIO(_make_pdf_bytes()), "old.pdf")},
        content_type="multipart/form-data",
    ).get_json()["data"]
    uf = db.session.get(UploadedFile, up_ok["file_id"])
    uf.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.session.commit()

    clean = client.post("/api/v1/super-admin/maintenance/cleanup", headers=h_sa)
    assert clean.status_code == 200
    assert clean.get_json()["data"]["purged_files"] == 1


def test_auto_queue_cash_orders_skips_admin_approval(client):
    _, h_admin, creds = _setup_store_and_agent(client)

    # Enable auto_queue_cash_orders
    s_resp = client.put(
        "/api/v1/store/settings",
        headers=h_admin,
        json={
            "allow_cash_payment": True,
            "allow_online_payment": True,
            "allow_customer_printer_selection": False,
            "auto_approve_paid_orders": True,
            "auto_queue_cash_orders": True,
            "retention_hours": 24,
        },
    )
    assert s_resp.status_code == 200

    up = client.post(
        "/api/v1/public/stores/smart-computer/upload",
        data={"file": (io.BytesIO(_make_pdf_bytes()), "instant.pdf")},
        content_type="multipart/form-data",
    ).get_json()["data"]

    order = client.post(
        "/api/v1/public/stores/smart-computer/orders",
        json={"payment_method": "cash", "items": [{"file_id": up["file_id"], "upload_token": up["upload_token"]}]},
    ).get_json()["data"]
    assert order["status"] == "processing"

    # Agent immediately polls the job without admin clicking Confirm Cash
    ph, pb = _signed_headers("POST", "/api/v1/agent/jobs/poll", {}, creds)
    polled = client.post("/api/v1/agent/jobs/poll", data=pb, headers=ph).get_json()["data"]
    assert polled is not None
    assert polled["file"]["original_filename"] == "instant.pdf"
