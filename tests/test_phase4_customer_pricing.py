import io
import fitz
import pytest
from app import create_app
from app_config import TestConfig
from config.database import seed_reference_data
from config.extensions import db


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


def _make_pdf_bytes(num_pages: int = 3) -> bytes:
    doc = fitz.open()
    for i in range(num_pages):
        page = doc.new_page()
        page.insert_text((50, 50), f"SmartPrintX Test Page {i + 1}")
    data = doc.tobytes()
    doc.close()
    return data


def _create_store(client, email="a@test.com", slug="shop-a"):
    resp = client.post(
        "/api/v1/auth/register-store",
        json={
            "full_name": "Shop Owner",
            "email": email,
            "phone": "9876543210",
            "password": "StrongPassword123!",
            "store_name": "Shop A",
            "store_slug": slug,
        },
    )
    assert resp.status_code == 201
    return resp.get_json()["data"]


def test_upload_validation_preview_pricing_and_order_flow(client):
    store = _create_store(client)
    slug = store["store"]["slug"]

    # Reject fake PDF (signature mismatch)
    fake_resp = client.post(
        f"/api/v1/public/stores/{slug}/upload",
        data={"file": (io.BytesIO(b"not-a-pdf"), "fake.pdf")},
        content_type="multipart/form-data",
    )
    assert fake_resp.status_code == 400

    # Upload real 3-page PDF
    pdf_bytes = _make_pdf_bytes(3)
    up_resp = client.post(
        f"/api/v1/public/stores/{slug}/upload",
        data={"file": (io.BytesIO(pdf_bytes), "notes.pdf")},
        content_type="multipart/form-data",
    )
    assert up_resp.status_code == 201
    up = up_resp.get_json()["data"]
    assert up["page_count"] == 3

    # Preview page 1 works with upload_token, fails without it
    assert (
        client.get(
            f"/api/v1/public/stores/{slug}/files/{up['file_id']}/preview?page=1&token={up['upload_token']}"
        ).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/public/stores/{slug}/files/{up['file_id']}/preview?page=1&token=wrong").status_code == 404
    )

    # Quote: 3 pages, A4 B&W duplex, 2 copies -> 2 physical sheets/copy = 4 sheets; 3 sides * 2 copies * ₹1.50 = ₹9.00
    quote_resp = client.post(
        f"/api/v1/public/stores/{slug}/quote",
        json={
            "items": [
                {
                    "file_id": up["file_id"],
                    "upload_token": up["upload_token"],
                    "paper_size": "A4",
                    "color_mode": "bw",
                    "duplex_mode": "long_edge",
                    "copies": 2,
                    "page_range": "all",
                }
            ]
        },
    )
    assert quote_resp.status_code == 200
    q = quote_resp.get_json()["data"]
    assert q["items"][0]["physical_sheets_count"] == 4
    assert q["total_amount"] == "9.00"

    # Create zero-login order (backend recomputes ₹9.00)
    ord_resp = client.post(
        f"/api/v1/public/stores/{slug}/orders",
        json={
            "customer_name": "Walk-in Rahul",
            "payment_method": "cash",
            "items": [
                {
                    "file_id": up["file_id"],
                    "upload_token": up["upload_token"],
                    "paper_size": "A4",
                    "color_mode": "bw",
                    "duplex_mode": "long_edge",
                    "copies": 2,
                    "page_range": "all",
                }
            ],
        },
    )
    assert ord_resp.status_code == 201
    order = ord_resp.get_json()["data"]
    assert order["total_amount"] == "9.00"

    # Track order with tracking_token (no login)
    track_resp = client.get(
        f"/api/v1/public/stores/{slug}/orders/{order['order_number']}/track?token={order['tracking_token']}"
    )
    assert track_resp.status_code == 200
    assert track_resp.get_json()["data"]["items"][0]["filename"] == "notes.pdf"


def test_cross_store_file_isolation_and_custom_pricing(client):
    store_a = _create_store(client, "a@test.com", "shop-a")
    store_b = _create_store(client, "b@test.com", "shop-b")
    headers_a = {"Authorization": f"Bearer {store_a['access_token']}"}

    # Store A updates A4 B&W single rate to ₹5.00
    rule_resp = client.post(
        "/api/v1/store/pricing/rules",
        headers=headers_a,
        json={
            "paper_size": "A4",
            "color_mode": "bw",
            "duplex_mode": "single",
            "quality": "high",
            "rate_per_page_side": "5.00",
        },
    )
    assert rule_resp.status_code == 201

    # Upload to Store A
    up = client.post(
        "/api/v1/public/stores/shop-a/upload",
        data={"file": (io.BytesIO(_make_pdf_bytes(4)), "doc.pdf")},
        content_type="multipart/form-data",
    ).get_json()["data"]

    # Cannot use Store A's file in Store B's order!
    cross = client.post(
        "/api/v1/public/stores/shop-b/orders",
        json={
            "payment_method": "cash",
            "items": [{"file_id": up["file_id"], "upload_token": up["upload_token"]}],
        },
    )
    assert cross.status_code == 404

    # Page range "1-2, 4" = 3 pages * ₹5.00 = ₹15.00
    q = client.post(
        "/api/v1/public/stores/shop-a/quote",
        json={
            "items": [
                {
                    "file_id": up["file_id"],
                    "upload_token": up["upload_token"],
                    "quality": "high",
                    "page_range": "1-2, 4",
                }
            ]
        },
    ).get_json()["data"]
    assert q["total_amount"] == "15.00"
