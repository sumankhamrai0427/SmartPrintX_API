import hashlib
import hmac
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from flask import current_app
from config.extensions import db, socketio
from models.agent import Agent
from models.audit_log import AuditLog
from models.print_job import PrintJob
from models.print_job_log import PrintJobAttempt, PrintJobLog
from models.print_order import PrintOrder
from models.print_order_item import PrintOrderItem
from models.printer import Printer
from models.system_models import Notification
from utils.security import generate_opaque_token


VALID_TRANSITIONS = {
    "Pending": {"Paid", "Queued", "Cancelled"},
    "Paid": {"Queued", "Cancelled"},
    "Queued": {"Assigned", "Cancelled"},
    "Assigned": {"Downloading", "Printing", "Queued", "Failed", "Requires Attention", "Cancelled"},
    "Downloading": {"Printing", "Queued", "Failed", "Requires Attention", "Cancelled"},
    "Printing": {"Completed", "Requires Attention", "Failed"},
    "Failed": {"Queued", "Cancelled"},
    "Requires Attention": {"Queued", "Cancelled"},
    "Completed": set(),
    "Cancelled": set(),
}


def select_best_printer(store_id: int, item: PrintOrderItem) -> Printer | None:
    """Route item to highest-priority enabled printer matching color/duplex/paper capabilities."""
    printers = (
        Printer.query.filter_by(store_id=store_id, is_enabled=True)
        .order_by(Printer.is_default.desc(), Printer.priority.asc(), Printer.id.asc())
        .all()
    )
    for p in printers:
        cap = p.capabilities
        if not cap:
            continue
        if item.color_mode == "color" and not cap.supports_color:
            continue
        if item.duplex_mode != "single" and not cap.supports_duplex:
            continue
        if cap.supported_paper_sizes and item.paper_size not in cap.supported_paper_sizes:
            continue
        return p
    return printers[0] if printers else None


def _log_job(job: PrintJob, actor_type: str, actor_id: int | None, from_st: str | None, to_st: str, msg: str):
    db.session.add(
        PrintJobLog(
            job_id=job.id,
            actor_type=actor_type,
            actor_id=actor_id,
            from_status=from_st,
            to_status=to_st,
            message=msg,
        )
    )


def create_jobs_for_order(order: PrintOrder, target_status: str = "Queued", actor_type: str = "system", actor_id: int | None = None):
    """Create PrintJob rows for any order items that do not already have an active job."""
    created = []
    for item in order.items:
        existing = PrintJob.query.filter_by(order_item_id=item.id, is_reprint=False).first()
        if existing:
            if existing.status in ("Pending", "Paid") and target_status == "Queued":
                old = existing.status
                existing.status = "Queued"
                _log_job(existing, actor_type, actor_id, old, "Queued", "Order released to print queue")
            continue

        printer = select_best_printer(order.store_id, item)
        job = PrintJob(
            store_id=order.store_id,
            order_id=order.id,
            order_item_id=item.id,
            printer_id=printer.id if printer else None,
            assigned_agent_id=printer.agent_id if printer else None,
            status=target_status,
            idempotency_key=str(uuid.uuid4()),
        )
        db.session.add(job)
        db.session.flush()
        _log_job(job, actor_type, actor_id, None, target_status, "Print job created")
        created.append(job)

    if target_status == "Queued" and order.status in ("pending_payment", "paid"):
        order.status = "processing"
    return created


def _reclaim_expired_leases(store_id: int):
    now = datetime.now(timezone.utc)
    expired = PrintJob.query.filter(
        PrintJob.store_id == store_id,
        PrintJob.status == "Assigned",
        PrintJob.lease_expires_at < now,
    ).all()
    for job in expired:
        job.status = "Queued"
        job.lease_token = None
        job.lease_expires_at = None
        _log_job(job, "system", None, "Assigned", "Queued", "Lease expired before download; returned to queue")


def poll_next_job(agent: Agent):
    _reclaim_expired_leases(agent.store_id)
    printer_ids = [p.id for p in Printer.query.filter_by(agent_id=agent.id, is_enabled=True).all()]
    if not printer_ids:
        db.session.commit()
        return None

    job = (
        PrintJob.query.filter(
            PrintJob.store_id == agent.store_id,
            PrintJob.status == "Queued",
            PrintJob.printer_id.in_(printer_ids),
        )
        .order_by(PrintJob.created_at.asc(), PrintJob.id.asc())
        .first()
    )
    if not job:
        db.session.commit()
        return None

    now = datetime.now(timezone.utc)
    lease_token = generate_opaque_token(24)
    job.status = "Assigned"
    job.assigned_agent_id = agent.id
    job.lease_token = lease_token
    job.lease_expires_at = now + timedelta(seconds=120)
    job.attempt_count += 1
    job.started_at = job.started_at or now

    db.session.add(
        PrintJobAttempt(
            job_id=job.id,
            agent_id=agent.id,
            attempt_number=job.attempt_count,
            status="Assigned",
            started_at=now,
        )
    )
    _log_job(job, "agent", agent.id, "Queued", "Assigned", f"Leased to agent {agent.hostname}")
    db.session.commit()

    item = job.order_item
    printer = job.printer
    cfg = printer.configuration if printer else None
    cap = printer.capabilities if printer else None
    uf = item.uploaded_file

    return {
        "job_id": job.id,
        "idempotency_key": job.idempotency_key,
        "lease_token": lease_token,
        "lease_expires_at": job.lease_expires_at.isoformat(),
        "printer_physical_name": printer.physical_name if printer else None,
        "file": {
            "original_filename": uf.original_filename,
            "sha256_hash": uf.sha256_hash,
            "is_converted_pdf": bool(uf.converted_pdf_key),
        },
        "print_settings": {
            "paper_size": item.paper_size,
            "color_mode": item.color_mode,
            "duplex_mode": item.duplex_mode,
            "orientation": item.orientation,
            "quality": item.quality,
            "copies": item.copies,
            "page_range": item.page_range,
            "pages_per_sheet": item.pages_per_sheet,
            "scaling_mode": item.scaling_mode,
            "collate": item.collate,
            "density_mode": cfg.density_mode if cfg else "normal",
            "toner_save": cfg.toner_save if cfg else False,
            "hardware_density_supported": cap.hardware_density_supported if cap else False,
            "preprocessing_settings": cfg.preprocessing_settings_json if cfg else {},
        },
    }


def create_signed_job_download_path(agent: Agent, job_id: int):
    job = PrintJob.query.filter_by(id=job_id, store_id=agent.store_id, assigned_agent_id=agent.id).first()
    if not job:
        return None, "Print job not found for this agent", 404
    if job.status not in ("Assigned", "Downloading"):
        return None, f"Job in status '{job.status}' cannot be downloaded", 400

    exp = int(time.time()) + 120
    payload = f"{job.id}:{agent.id}:{exp}"
    sig = hmac.new(current_app.config["SECRET_KEY"].encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return {
        "download_path": f"/api/v1/agent/jobs/{job.id}/file?agent_id={agent.id}&exp={exp}&sig={sig}",
        "expires_at": exp,
    }, None, 200


def resolve_signed_job_file(job_id: int, agent_id: int, exp: int, sig: str):
    if int(time.time()) > exp:
        return None, None, "Download link expired", 403
    payload = f"{job_id}:{agent_id}:{exp}"
    expected = hmac.new(current_app.config["SECRET_KEY"].encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig or ""):
        return None, None, "Invalid download signature", 403

    job = PrintJob.query.filter_by(id=job_id, assigned_agent_id=agent_id).first()
    if not job:
        return None, None, "Job not found", 404

    uf = job.order_item.uploaded_file
    rel = uf.converted_pdf_key or uf.stored_key
    abs_path = os.path.join(current_app.config["LOCAL_STORAGE_PATH"], rel)
    if not os.path.isfile(abs_path):
        return None, None, "Document file missing", 404
    return abs_path, uf.original_filename, None, 200


def update_agent_job_status(agent: Agent, job_id: int, data: dict):
    job = PrintJob.query.filter_by(id=job_id, store_id=agent.store_id, assigned_agent_id=agent.id).first()
    if not job:
        return None, "Job not found for this agent", 404

    new_status = data["status"]
    if new_status != job.status and new_status not in VALID_TRANSITIONS.get(job.status, set()):
        return None, f"Invalid state transition {job.status} -> {new_status}", 400

    old_status = job.status
    now = datetime.now(timezone.utc)
    job.status = new_status
    if data.get("spooler_job_id") is not None:
        job.spooler_job_id = data["spooler_job_id"]
    if data.get("error_message"):
        job.last_error = data["error_message"]
    if new_status == "Completed":
        job.completed_at = now
        job.lease_token = None

    attempt = (
        PrintJobAttempt.query.filter_by(job_id=job.id, agent_id=agent.id)
        .order_by(PrintJobAttempt.id.desc())
        .first()
    )
    if attempt:
        attempt.status = new_status
        if data.get("spooler_job_id") is not None:
            attempt.spooler_job_id = data["spooler_job_id"]
        if data.get("error_message"):
            attempt.error_message = data["error_message"]
        if new_status in ("Completed", "Failed", "Requires Attention"):
            attempt.ended_at = now

    _log_job(job, "agent", agent.id, old_status, new_status, data.get("error_message") or f"Status -> {new_status}")

    # Sync parent order status when all active jobs complete
    order = job.order
    all_jobs = PrintJob.query.filter_by(order_id=order.id).all()
    if all_jobs and all(j.status == "Completed" for j in all_jobs if j.status != "Cancelled"):
        order.status = "ready"
        db.session.add(
            Notification(
                store_id=order.store_id,
                order_id=order.id,
                event_type="order.ready",
                title=f"Order {order.order_number} Ready",
                body="All print jobs completed successfully.",
            )
        )
    elif new_status in ("Failed", "Requires Attention"):
        db.session.add(
            Notification(
                store_id=order.store_id,
                order_id=order.id,
                event_type="job.attention",
                title=f"Job #{job.id} {new_status}",
                body=data.get("error_message") or "Printer requires operator attention.",
            )
        )

    db.session.commit()
    socketio.emit("job.status_changed", {"job_id": job.id, "status": job.status, "order_id": order.id})
    return {"job_id": job.id, "status": job.status, "order_status": order.status}, None, 200


# --- Store Admin Queue & Order Actions ---

def list_store_orders(store_id: int):
    orders = PrintOrder.query.filter_by(store_id=store_id).order_by(PrintOrder.id.desc()).limit(100).all()
    return [
        {
            "id": o.id,
            "order_number": o.order_number,
            "customer_name": o.customer.name if o.customer else "Walk-in",
            "customer_phone": o.customer.phone if o.customer else None,
            "status": o.status,
            "payment_method": o.payment_method,
            "payment_status": o.payment_status,
            "total_amount": str(o.total_amount),
            "created_at": o.created_at.isoformat(),
            "items_count": len(o.items),
        }
        for o in orders
    ]


def list_store_queue(store_id: int):
    jobs = PrintJob.query.filter_by(store_id=store_id).order_by(PrintJob.id.desc()).limit(150).all()
    return [
        {
            "id": j.id,
            "order_id": j.order_id,
            "order_number": j.order.order_number,
            "customer_name": j.order.customer.name if j.order.customer else "Walk-in",
            "filename": j.order_item.uploaded_file.original_filename,
            "pages": j.order_item.selected_pages_count,
            "copies": j.order_item.copies,
            "paper_size": j.order_item.paper_size,
            "color_mode": j.order_item.color_mode,
            "duplex_mode": j.order_item.duplex_mode,
            "amount": str(j.order_item.line_total),
            "payment_status": j.order.payment_status,
            "printer_id": j.printer_id,
            "printer_name": j.printer.display_name if j.printer else None,
            "status": j.status,
            "attempt_count": j.attempt_count,
            "spooler_job_id": j.spooler_job_id,
            "is_reprint": j.is_reprint,
            "last_error": j.last_error,
            "created_at": j.created_at.isoformat(),
        }
        for j in jobs
    ]


def admin_approve_order(store_id: int, order_id: int, actor_id: int):
    order = PrintOrder.query.filter_by(id=order_id, store_id=store_id).first()
    if not order:
        return None, "Order not found in this store", 404
    create_jobs_for_order(order, target_status="Queued", actor_type="admin", actor_id=actor_id)
    db.session.add(AuditLog(store_id=store_id, actor_user_id=actor_id, action="order.approved", entity_type="print_order", entity_id=str(order.id)))
    db.session.commit()
    return {"order_id": order.id, "status": order.status}, None, 200


def admin_mark_order_status(store_id: int, order_id: int, actor_id: int, new_status: str):
    order = PrintOrder.query.filter_by(id=order_id, store_id=store_id).first()
    if not order:
        return None, "Order not found in this store", 404
    order.status = new_status
    db.session.add(AuditLog(store_id=store_id, actor_user_id=actor_id, action=f"order.{new_status}", entity_type="print_order", entity_id=str(order.id)))
    db.session.commit()
    return {"order_id": order.id, "status": order.status}, None, 200


def admin_assign_job_printer(store_id: int, job_id: int, printer_id: int, actor_id: int):
    job = PrintJob.query.filter_by(id=job_id, store_id=store_id).first()
    if not job:
        return None, "Job not found in this store", 404
    if job.status in ("Printing", "Completed"):
        return None, f"Cannot change printer while job is {job.status}", 400
    printer = Printer.query.filter_by(id=printer_id, store_id=store_id, is_enabled=True).first()
    if not printer:
        return None, "Printer not found or disabled in this store", 404
    job.printer_id = printer.id
    job.assigned_agent_id = printer.agent_id
    _log_job(job, "admin", actor_id, job.status, job.status, f"Assigned to printer {printer.display_name}")
    db.session.add(AuditLog(store_id=store_id, actor_user_id=actor_id, action="job.printer_assigned", entity_type="print_job", entity_id=str(job.id)))
    db.session.commit()
    return {"job_id": job.id, "printer_id": printer.id}, None, 200


def admin_retry_job(store_id: int, job_id: int, actor_id: int):
    job = PrintJob.query.filter_by(id=job_id, store_id=store_id).first()
    if not job:
        return None, "Job not found in this store", 404
    if job.status not in ("Failed", "Requires Attention"):
        return None, "Only Failed or Requires Attention jobs can be retried", 400
    old = job.status
    job.status = "Queued"
    job.lease_token = None
    job.lease_expires_at = None
    _log_job(job, "admin", actor_id, old, "Queued", "Operator authorized retry")
    db.session.add(AuditLog(store_id=store_id, actor_user_id=actor_id, action="job.retried", entity_type="print_job", entity_id=str(job.id)))
    db.session.commit()
    return {"job_id": job.id, "status": job.status}, None, 200


def admin_reprint_job(store_id: int, job_id: int, actor_id: int):
    orig = PrintJob.query.filter_by(id=job_id, store_id=store_id).first()
    if not orig:
        return None, "Job not found in this store", 404
    reprint = PrintJob(
        store_id=store_id,
        order_id=orig.order_id,
        order_item_id=orig.order_item_id,
        printer_id=orig.printer_id,
        assigned_agent_id=orig.assigned_agent_id,
        status="Queued",
        idempotency_key=str(uuid.uuid4()),
        is_reprint=True,
        reprint_authorized_by=actor_id,
    )
    db.session.add(reprint)
    db.session.flush()
    _log_job(reprint, "admin", actor_id, None, "Queued", f"Authorized reprint of job #{orig.id}")
    db.session.add(AuditLog(store_id=store_id, actor_user_id=actor_id, action="job.reprint", entity_type="print_job", entity_id=str(reprint.id)))
    db.session.commit()
    return {"job_id": reprint.id, "status": reprint.status, "is_reprint": True}, None, 201


def admin_cancel_job(store_id: int, job_id: int, actor_id: int):
    job = PrintJob.query.filter_by(id=job_id, store_id=store_id).first()
    if not job:
        return None, "Job not found in this store", 404
    if job.status in ("Completed", "Cancelled"):
        return None, f"Job is already {job.status}", 400
    old = job.status
    job.status = "Cancelled"
    _log_job(job, "admin", actor_id, old, "Cancelled", "Cancelled by operator")
    db.session.add(AuditLog(store_id=store_id, actor_user_id=actor_id, action="job.cancelled", entity_type="print_job", entity_id=str(job.id)))
    db.session.commit()
    return {"job_id": job.id, "status": job.status}, None, 200
