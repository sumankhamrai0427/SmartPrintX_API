import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import func
from config.extensions import db
from models.agent import Agent
from models.audit_log import AuditLog
from models.payment import Payment, PaymentWebhook, Refund
from models.print_job import PrintJob
from models.print_order import PrintOrder
from models.print_order_item import PrintOrderItem
from models.store import Store
from models.store_setting import StoreSetting
from models.system_models import Notification
from services.job_service import create_jobs_for_order


def mark_cash_paid(store_id: int, order_id: int, actor_id: int):
    order = PrintOrder.query.filter_by(id=order_id, store_id=store_id).first()
    if not order:
        return None, "Order not found in this store", 404
    if order.payment_status == "paid":
        return None, "Order is already paid", 400

    now = datetime.now(timezone.utc)
    payment = Payment(
        store_id=store_id,
        order_id=order.id,
        provider="cash",
        provider_payment_id=f"CASH-{uuid.uuid4().hex[:12].upper()}",
        amount=order.total_amount,
        currency=order.store.currency if hasattr(order, "store") and order.store else "INR",
        status="captured",
        verified_at=now,
    )
    db.session.add(payment)
    order.payment_status = "paid"
    order.status = "paid"

    setting = StoreSetting.query.filter_by(store_id=store_id).first()
    target = "Queued" if (not setting or setting.auto_approve_paid_orders) else "Paid"
    create_jobs_for_order(order, target_status=target, actor_type="admin", actor_id=actor_id)

    db.session.add(
        Notification(
            store_id=store_id,
            order_id=order.id,
            event_type="payment.confirmed",
            title=f"Cash Payment Confirmed ({order.order_number})",
            body=f"₹{order.total_amount} received at counter.",
        )
    )
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="payment.cash_confirmed",
            entity_type="print_order",
            entity_id=str(order.id),
        )
    )
    db.session.commit()
    return {"order_id": order.id, "payment_status": order.payment_status, "status": order.status}, None, 200


def create_razorpay_checkout_order(store_slug: str, order_number: str, tracking_token: str):
    store = Store.query.filter_by(slug=store_slug.lower(), status="active").first()
    if not store:
        return None, "Store not found", 404
    order = PrintOrder.query.filter_by(store_id=store.id, order_number=order_number, tracking_token=tracking_token).first()
    if not order:
        return None, "Order not found", 404
    if order.payment_status == "paid":
        return None, "Order already paid", 400

    key_id = os.getenv("RAZORPAY_KEY_ID", "")
    key_secret = os.getenv("RAZORPAY_KEY_SECRET", "")
    if not key_id or not key_secret:
        return None, "Razorpay keys are not configured on this server", 503

    # Deterministic local/test order id or Razorpay API call
    import urllib.request
    import base64

    amount_paise = int(Decimal(str(order.total_amount)) * 100)
    payload = json.dumps({
        "amount": amount_paise,
        "currency": store.currency,
        "receipt": order.order_number,
    }).encode("utf-8")
    auth = base64.b64encode(f"{key_id}:{key_secret}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        "https://api.razorpay.com/v1/orders",
        data=payload,
        headers={"Authorization": f"Basic {auth}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        rz_order = json.loads(resp.read().decode("utf-8"))

    payment = Payment(
        store_id=store.id,
        order_id=order.id,
        provider="razorpay",
        provider_order_id=rz_order["id"],
        amount=order.total_amount,
        currency=store.currency,
        status="created",
    )
    db.session.add(payment)
    db.session.commit()
    return {"razorpay_order_id": rz_order["id"], "amount": amount_paise, "currency": store.currency, "key_id": key_id}, None, 200


def verify_razorpay_checkout(store_slug: str, order_number: str, data: dict):
    store = Store.query.filter_by(slug=store_slug.lower()).first()
    if not store:
        return None, "Store not found", 404
    order = PrintOrder.query.filter_by(
        store_id=store.id, order_number=order_number, tracking_token=data.get("tracking_token")
    ).first()
    if not order:
        return None, "Order not found", 404

    secret = os.getenv("RAZORPAY_KEY_SECRET", "")
    if not secret:
        return None, "Razorpay secret not configured", 503

    msg = f"{data['razorpay_order_id']}|{data['razorpay_payment_id']}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, data["razorpay_signature"]):
        return None, "Invalid payment signature", 400

    _capture_razorpay_payment(order, data["razorpay_order_id"], data["razorpay_payment_id"])
    db.session.commit()
    return {"order_number": order.order_number, "payment_status": order.payment_status, "status": order.status}, None, 200


def _capture_razorpay_payment(order: PrintOrder, rz_order_id: str, rz_payment_id: str):
    if order.payment_status == "paid":
        return
    now = datetime.now(timezone.utc)
    payment = Payment.query.filter_by(provider_order_id=rz_order_id).first()
    if not payment:
        payment = Payment(
            store_id=order.store_id,
            order_id=order.id,
            provider="razorpay",
            provider_order_id=rz_order_id,
            amount=order.total_amount,
            status="captured",
            verified_at=now,
        )
        db.session.add(payment)
    payment.provider_payment_id = rz_payment_id
    payment.status = "captured"
    payment.verified_at = now

    order.payment_status = "paid"
    order.status = "paid"
    setting = StoreSetting.query.filter_by(store_id=order.store_id).first()
    target = "Queued" if (not setting or setting.auto_approve_paid_orders) else "Paid"
    create_jobs_for_order(order, target_status=target, actor_type="system")

    db.session.add(
        Notification(
            store_id=order.store_id,
            order_id=order.id,
            event_type="payment.confirmed",
            title=f"Online Payment Verified ({order.order_number})",
            body=f"₹{order.total_amount} captured via Razorpay.",
        )
    )


def handle_razorpay_webhook(raw_body: bytes, sig_header: str, event_id: str):
    secret = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
    if not secret:
        return None, "Webhook secret not configured", 503

    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    sig_valid = hmac.compare_digest(expected, sig_header or "")
    if not sig_valid:
        return None, "Invalid webhook signature", 400

    # Idempotency: ignore duplicate event_id
    if PaymentWebhook.query.filter_by(event_id=event_id).first():
        return {"duplicate": True}, None, 200

    payload = json.loads(raw_body.decode("utf-8"))
    event_type = payload.get("event", "")
    wh = PaymentWebhook(
        provider="razorpay",
        event_id=event_id,
        event_type=event_type,
        payload_json=payload,
        signature_valid=True,
        processed_at=datetime.now(timezone.utc),
    )
    db.session.add(wh)

    if event_type == "payment.captured":
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
        rz_order_id = entity.get("order_id")
        rz_payment_id = entity.get("id")
        if rz_order_id:
            payment = Payment.query.filter_by(provider_order_id=rz_order_id).first()
            if payment:
                order = PrintOrder.query.get(payment.order_id)
                if order:
                    _capture_razorpay_payment(order, rz_order_id, rz_payment_id)

    db.session.commit()
    return {"processed": True}, None, 200


def issue_refund(store_id: int, order_id: int, actor_id: int, reason: str):
    order = PrintOrder.query.filter_by(id=order_id, store_id=store_id).first()
    if not order:
        return None, "Order not found in this store", 404
    if order.payment_status != "paid":
        return None, "Only paid orders can be refunded", 400

    payment = Payment.query.filter_by(order_id=order.id, store_id=store_id, status="captured").first()
    if not payment:
        return None, "Captured payment record not found", 404

    refund = Refund(
        store_id=store_id,
        payment_id=payment.id,
        provider_refund_id=f"RF-{uuid.uuid4().hex[:12].upper()}",
        amount=payment.amount,
        reason=reason,
        status="processed",
        initiated_by=actor_id,
    )
    db.session.add(refund)
    payment.status = "refunded"
    order.payment_status = "refunded"
    order.status = "refunded"

    # Cancel any queued jobs
    PrintJob.query.filter(PrintJob.order_id == order.id, PrintJob.status.in_(["Pending", "Paid", "Queued"])).update(
        {"status": "Cancelled"}, synchronize_session=False
    )
    db.session.add(AuditLog(store_id=store_id, actor_user_id=actor_id, action="order.refunded", entity_type="print_order", entity_id=str(order.id)))
    db.session.commit()
    return {"refund_id": refund.id, "order_status": order.status}, None, 200


def get_store_reports(store_id: int):
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    orders_today = PrintOrder.query.filter(PrintOrder.store_id == store_id, PrintOrder.created_at >= today_start).count()
    completed_orders = PrintOrder.query.filter(PrintOrder.store_id == store_id, PrintOrder.status.in_(["ready", "delivered"])).count()
    pending_orders = PrintOrder.query.filter(PrintOrder.store_id == store_id, PrintOrder.status.in_(["pending_payment", "paid", "processing"])).count()
    failed_jobs = PrintJob.query.filter(PrintJob.store_id == store_id, PrintJob.status.in_(["Failed", "Requires Attention"])).count()
    active_agents = Agent.query.filter_by(store_id=store_id, status="online").count()

    total_rev = (
        db.session.query(func.coalesce(func.sum(PrintOrder.total_amount), 0))
        .filter(PrintOrder.store_id == store_id, PrintOrder.payment_status == "paid")
        .scalar()
    )
    bw_pages = (
        db.session.query(func.coalesce(func.sum(PrintOrderItem.selected_pages_count * PrintOrderItem.copies), 0))
        .filter(PrintOrderItem.store_id == store_id, PrintOrderItem.color_mode == "bw")
        .scalar()
    )
    color_pages = (
        db.session.query(func.coalesce(func.sum(PrintOrderItem.selected_pages_count * PrintOrderItem.copies), 0))
        .filter(PrintOrderItem.store_id == store_id, PrintOrderItem.color_mode == "color")
        .scalar()
    )

    return {
        "orders_today": orders_today,
        "completed_orders": completed_orders,
        "pending_orders": pending_orders,
        "failed_jobs": failed_jobs,
        "active_agents": active_agents,
        "total_revenue": str(Decimal(str(total_rev or 0)).quantize(Decimal("0.01"))),
        "bw_pages": int(bw_pages or 0),
        "color_pages": int(color_pages or 0),
    }
