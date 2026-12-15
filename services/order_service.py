import secrets
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from config.extensions import db
from models.customer_profile import CustomerProfile
from models.print_order import PrintOrder
from models.print_order_item import PrintOrderItem
from models.store import Store
from models.store_setting import StoreSetting
from models.uploaded_file import UploadedFile
from services.pricing_service import calculate_item_quote
from utils.security import hash_token


def _validate_store_and_files(store_id: int, items_data: list[dict]):
    resolved = []
    for idx, item in enumerate(items_data):
        uf = UploadedFile.query.filter_by(id=item["file_id"], store_id=store_id, deleted_at=None).first()
        if not uf or uf.upload_token_hash != hash_token(item["upload_token"]):
            return None, f"Item {idx + 1}: uploaded file not found or unauthorized for this store", 404
        resolved.append((uf, item))
    return resolved, None, 200


def compute_order_quote(store_slug: str, items_data: list[dict]):
    store = Store.query.filter_by(slug=store_slug.lower(), status="active").first()
    if not store:
        return None, "Store not found or inactive", 404

    resolved, err, code = _validate_store_and_files(store.id, items_data)
    if err:
        return None, err, code

    quoted_items = []
    subtotal = Decimal("0.00")

    try:
        for uf, opts in resolved:
            calc = calculate_item_quote(store.id, uf, opts)
            subtotal += calc["line_total"]
            quoted_items.append(
                {
                    "file_id": uf.id,
                    "original_filename": uf.original_filename,
                    "page_count": uf.page_count,
                    "selected_pages_count": calc["selected_pages_count"],
                    "physical_sheets_count": calc["physical_sheets_count"],
                    "copies": opts.get("copies", 1),
                    "unit_price": str(calc["unit_price"]),
                    "line_total": str(calc["line_total"]),
                }
            )
    except ValueError as exc:
        return None, str(exc), 400

    return {
        "currency": store.currency,
        "subtotal_amount": str(subtotal),
        "service_amount": "0.00",
        "total_amount": str(subtotal),
        "items": quoted_items,
    }, None, 200


def create_customer_order(store_slug: str, data: dict):
    store = Store.query.filter_by(slug=store_slug.lower(), status="active").first()
    if not store:
        return None, "Store not found or inactive", 404

    settings = StoreSetting.query.filter_by(store_id=store.id).first()
    payment_method = data.get("payment_method", "cash")
    if payment_method == "cash" and settings and not settings.allow_cash_payment:
        return None, "Counter cash payment is disabled for this store", 400
    if payment_method == "razorpay" and settings and not settings.allow_online_payment:
        return None, "Online payment is disabled for this store", 400

    resolved, err, code = _validate_store_and_files(store.id, data["items"])
    if err:
        return None, err, code

    customer = CustomerProfile(
        store_id=store.id,
        user_id=None,
        name=data.get("customer_name") or "Walk-in Customer",
        phone=data.get("customer_phone"),
    )
    db.session.add(customer)
    db.session.flush()

    order_number = f"SPX-{datetime.now(timezone.utc).strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"
    tracking_token = str(uuid.uuid4())

    order = PrintOrder(
        store_id=store.id,
        customer_id=customer.id,
        order_number=order_number,
        tracking_token=tracking_token,
        status="pending_payment",
        payment_method=payment_method,
        payment_status="unpaid",
        subtotal_amount=Decimal("0.00"),
        service_amount=Decimal("0.00"),
        total_amount=Decimal("0.00"),
    )
    db.session.add(order)
    db.session.flush()

    subtotal = Decimal("0.00")
    try:
        for uf, opts in resolved:
            calc = calculate_item_quote(store.id, uf, opts)
            subtotal += calc["line_total"]
            db.session.add(
                PrintOrderItem(
                    store_id=store.id,
                    order_id=order.id,
                    uploaded_file_id=uf.id,
                    paper_size=opts.get("paper_size", "A4").upper(),
                    color_mode=opts.get("color_mode", "bw"),
                    duplex_mode=opts.get("duplex_mode", "single"),
                    orientation=opts.get("orientation", "portrait"),
                    quality=opts.get("quality", "normal"),
                    copies=int(opts.get("copies", 1)),
                    page_range=opts.get("page_range", "all"),
                    selected_pages_count=calc["selected_pages_count"],
                    physical_sheets_count=calc["physical_sheets_count"],
                    pages_per_sheet=int(opts.get("pages_per_sheet", 1)),
                    scaling_mode=opts.get("scaling_mode", "fit"),
                    collate=bool(opts.get("collate", True)),
                    unit_price=calc["unit_price"],
                    line_total=calc["line_total"],
                )
            )
    except ValueError as exc:
        db.session.rollback()
        return None, str(exc), 400

    order.subtotal_amount = subtotal
    order.total_amount = subtotal
    db.session.flush()

    if payment_method == "cash" and settings and settings.auto_queue_cash_orders:
        from services.job_service import create_jobs_for_order
        create_jobs_for_order(order, target_status="Queued", actor_type="system")

    db.session.commit()

    return {
        "order_id": order.id,
        "order_number": order.order_number,
        "tracking_token": order.tracking_token,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "total_amount": str(order.total_amount),
        "currency": store.currency,
    }, None, 201


def track_customer_order(store_slug: str, order_number: str, tracking_token: str):
    store = Store.query.filter_by(slug=store_slug.lower()).first()
    if not store:
        return None, "Store not found", 404

    order = PrintOrder.query.filter_by(
        store_id=store.id,
        order_number=order_number,
        tracking_token=tracking_token,
    ).first()
    if not order:
        return None, "Order not found or invalid tracking token", 404

    return {
        "order_number": order.order_number,
        "store_name": store.name,
        "status": order.status,
        "payment_method": order.payment_method,
        "payment_status": order.payment_status,
        "total_amount": str(order.total_amount),
        "currency": store.currency,
        "created_at": order.created_at.isoformat(),
        "items": [
            {
                "id": item.id,
                "filename": item.uploaded_file.original_filename,
                "paper_size": item.paper_size,
                "color_mode": item.color_mode,
                "duplex_mode": item.duplex_mode,
                "copies": item.copies,
                "selected_pages_count": item.selected_pages_count,
                "physical_sheets_count": item.physical_sheets_count,
                "line_total": str(item.line_total),
            }
            for item in order.items
        ],
    }, None, 200
