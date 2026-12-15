from flask import g, request, send_file
from models.system_models import Notification
from config.extensions import db
from services.job_service import (
    admin_approve_order,
    admin_assign_job_printer,
    admin_cancel_job,
    admin_mark_order_status,
    admin_reprint_job,
    admin_retry_job,
    create_signed_job_download_path,
    list_store_orders,
    list_store_queue,
    poll_next_job,
    resolve_signed_job_file,
    update_agent_job_status,
)
from services.payment_service import (
    create_razorpay_checkout_order,
    get_store_reports,
    handle_razorpay_webhook,
    issue_refund,
    mark_cash_paid,
    verify_razorpay_checkout,
)
from services.super_admin_service import list_audit_logs
from utils.response import error_response, success_response


# --- Agent Job Execution ---

def agent_jobs_poll():
    job_data = poll_next_job(g.agent)
    return success_response(data=job_data)


def agent_job_download_url(job_id: int):
    data, err, code = create_signed_job_download_path(g.agent, job_id)
    if err:
        return error_response(err, code)
    return success_response(data=data)


def agent_job_file_download(job_id: int):
    agent_id = int(request.args.get("agent_id", 0))
    exp = int(request.args.get("exp", 0))
    sig = request.args.get("sig", "")
    abs_path, filename, err, code = resolve_signed_job_file(job_id, agent_id, exp, sig)
    if err:
        return error_response(err, code)
    return send_file(abs_path, as_attachment=True, download_name=filename)


def agent_job_status_update(job_id: int):
    body = request.get_json(silent=True) or {}
    if not body.get("status"):
        return error_response("status is required", 400)
    data, err, code = update_agent_job_status(g.agent, job_id, body)
    if err:
        return error_response(err, code)
    return success_response(data=data)


# --- Store Admin Orders, Queue, Payments & Reports ---

def store_orders_list():
    return success_response(data=list_store_orders(g.store_id))


def store_queue_list():
    return success_response(data=list_store_queue(g.store_id))


def store_order_approve(order_id: int):
    data, err, code = admin_approve_order(g.store_id, order_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Order approved & queued")


def store_order_cash_paid(order_id: int):
    data, err, code = mark_cash_paid(g.store_id, order_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Cash payment confirmed")


def store_order_mark_ready(order_id: int):
    data, err, code = admin_mark_order_status(g.store_id, order_id, g.current_user.id, "ready")
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Order marked ready")


def store_order_mark_delivered(order_id: int):
    data, err, code = admin_mark_order_status(g.store_id, order_id, g.current_user.id, "delivered")
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Order marked delivered")


def store_order_refund(order_id: int):
    body = request.get_json(silent=True) or {}
    reason = body.get("reason", "Store operator refund")
    data, err, code = issue_refund(g.store_id, order_id, g.current_user.id, reason)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Refund processed")


def store_job_assign_printer(job_id: int):
    body = request.get_json(silent=True) or {}
    if not body.get("printer_id"):
        return error_response("printer_id is required", 400)
    data, err, code = admin_assign_job_printer(g.store_id, job_id, int(body["printer_id"]), g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Printer assigned")


def store_job_retry(job_id: int):
    data, err, code = admin_retry_job(g.store_id, job_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Job queued for retry")


def store_job_reprint(job_id: int):
    data, err, code = admin_reprint_job(g.store_id, job_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Reprint job queued", status_code=201)


def store_job_cancel(job_id: int):
    data, err, code = admin_cancel_job(g.store_id, job_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Job cancelled")


def store_reports_overview():
    return success_response(data=get_store_reports(g.store_id))


def store_notifications_list():
    notifs = Notification.query.filter_by(store_id=g.store_id).order_by(Notification.id.desc()).limit(50).all()
    return success_response(
        data=[
            {
                "id": n.id,
                "event_type": n.event_type,
                "title": n.title,
                "body": n.body,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in notifs
        ]
    )


def store_notification_read(notif_id: int):
    n = Notification.query.filter_by(id=notif_id, store_id=g.store_id).first()
    if not n:
        return error_response("Notification not found", 404)
    n.is_read = True
    db.session.commit()
    return success_response(data={"id": n.id, "is_read": True})


def store_audit_logs_list():
    return success_response(data=list_audit_logs(store_id=g.store_id))


# --- Public Razorpay & Webhook ---

def public_razorpay_order(slug: str, order_number: str):
    body = request.get_json(silent=True) or {}
    data, err, code = create_razorpay_checkout_order(slug, order_number, body.get("tracking_token", ""))
    if err:
        return error_response(err, code)
    return success_response(data=data)


def public_razorpay_verify(slug: str, order_number: str):
    body = request.get_json(silent=True) or {}
    data, err, code = verify_razorpay_checkout(slug, order_number, body)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Payment verified")


def razorpay_webhook():
    raw_body = request.get_data() or b""
    sig = request.headers.get("X-Razorpay-Signature", "")
    event_id = request.headers.get("X-Razorpay-Event-Id") or str(hash(raw_body))
    data, err, code = handle_razorpay_webhook(raw_body, sig, event_id)
    if err:
        return error_response(err, code)
    return success_response(data=data)
