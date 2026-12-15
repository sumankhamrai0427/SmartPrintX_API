import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from flask import current_app
from sqlalchemy import func
from config.extensions import db
from models.agent import Agent
from models.audit_log import AuditLog
from models.print_job import PrintJob
from models.print_order import PrintOrder
from models.store import Store
from models.subscription_plan import SubscriptionPlan
from models.system_models import StoreSubscription, SystemSetting
from models.uploaded_file import UploadedFile


def get_platform_dashboard():
    total_stores = Store.query.count()
    active_stores = Store.query.filter_by(status="active").count()
    suspended_stores = Store.query.filter_by(status="suspended").count()
    total_jobs = PrintJob.query.count()
    active_agents = Agent.query.filter_by(status="online").count()
    total_rev = (
        db.session.query(func.coalesce(func.sum(PrintOrder.total_amount), 0))
        .filter(PrintOrder.payment_status == "paid")
        .scalar()
    )
    storage_bytes = (
        db.session.query(func.coalesce(func.sum(UploadedFile.file_size_bytes), 0))
        .filter(UploadedFile.deleted_at.is_(None))
        .scalar()
    )
    return {
        "total_stores": total_stores,
        "active_stores": active_stores,
        "suspended_stores": suspended_stores,
        "total_jobs": total_jobs,
        "active_agents": active_agents,
        "total_revenue": str(Decimal(str(total_rev or 0)).quantize(Decimal("0.01"))),
        "storage_mb": round((storage_bytes or 0) / (1024 * 1024), 2),
    }


def list_all_stores():
    stores = Store.query.order_by(Store.id.desc()).all()
    return [
        {
            "id": s.id,
            "slug": s.slug,
            "name": s.name,
            "email": s.email,
            "phone": s.phone,
            "status": s.status,
            "created_at": s.created_at.isoformat(),
        }
        for s in stores
    ]


def update_store_status(store_id: int, status: str, actor_id: int):
    if status not in ("pending", "active", "suspended", "closed"):
        return None, "Invalid store status", 400
    store = Store.query.get(store_id)
    if not store:
        return None, "Store not found", 404
    store.status = status
    db.session.add(
        AuditLog(
            store_id=store.id,
            actor_user_id=actor_id,
            action=f"super_admin.store_{status}",
            entity_type="store",
            entity_id=str(store.id),
        )
    )
    db.session.commit()
    return {"id": store.id, "status": store.status}, None, 200


def list_plans():
    plans = SubscriptionPlan.query.order_by(SubscriptionPlan.monthly_price.asc()).all()
    return [
        {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "monthly_price": str(p.monthly_price),
            "max_printers": p.max_printers,
            "max_agents": p.max_agents,
            "max_storage_mb": p.max_storage_mb,
            "max_monthly_jobs": p.max_monthly_jobs,
            "is_active": p.is_active,
        }
        for p in plans
    ]


def assign_store_subscription(store_id: int, plan_id: int, actor_id: int):
    store = Store.query.get(store_id)
    plan = SubscriptionPlan.query.get(plan_id)
    if not store or not plan:
        return None, "Store or plan not found", 404
    StoreSubscription.query.filter_by(store_id=store_id, status="active").update({"status": "cancelled"})
    now = datetime.now(timezone.utc)
    sub = StoreSubscription(
        store_id=store_id,
        plan_id=plan_id,
        status="active",
        starts_at=now,
        ends_at=now + timedelta(days=30),
    )
    db.session.add(sub)
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="super_admin.subscription_assigned",
            entity_type="store_subscription",
            entity_id=str(plan_id),
        )
    )
    db.session.commit()
    return {"store_id": store_id, "plan": plan.code, "ends_at": sub.ends_at.isoformat()}, None, 200


def list_all_agents():
    agents = Agent.query.order_by(Agent.id.desc()).all()
    return [
        {
            "id": a.id,
            "store_id": a.store_id,
            "store_name": a.store.name if a.store else None,
            "hostname": a.hostname,
            "agent_version": a.agent_version,
            "status": a.status,
            "last_heartbeat_at": a.last_heartbeat_at.isoformat() if a.last_heartbeat_at else None,
        }
        for a in agents
    ]


def list_audit_logs(store_id: int | None = None):
    q = AuditLog.query
    if store_id is not None:
        q = q.filter_by(store_id=store_id)
    logs = q.order_by(AuditLog.id.desc()).limit(150).all()
    return [
        {
            "id": l.id,
            "store_id": l.store_id,
            "actor_user_id": l.actor_user_id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


def get_or_update_system_settings(data: dict | None = None, actor_id: int | None = None):
    rec = SystemSetting.query.filter_by(key="platform_limits").first()
    if not rec:
        rec = SystemSetting(
            key="platform_limits",
            value_json={"max_upload_size_mb": 50, "default_retention_hours": 24, "allow_new_registrations": True},
        )
        db.session.add(rec)
        db.session.commit()
    if data is not None:
        rec.value_json = data
        rec.updated_by = actor_id
        db.session.commit()
    return rec.value_json


def purge_expired_documents():
    """Phase 9 retention cleanup: remove expired uploaded files from disk and mark deleted_at."""
    now = datetime.now(timezone.utc)
    expired = UploadedFile.query.filter(UploadedFile.deleted_at.is_(None), UploadedFile.expires_at < now).all()
    root = current_app.config["LOCAL_STORAGE_PATH"]
    purged = 0
    for uf in expired:
        for rel in (uf.stored_key, uf.converted_pdf_key):
            if rel:
                p = os.path.join(root, rel)
                if os.path.isfile(p):
                    os.remove(p)
        uf.deleted_at = now
        purged += 1
    db.session.commit()
    return {"purged_files": purged}
