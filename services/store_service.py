import io
import os
from datetime import datetime, timezone
import segno
from config.extensions import db
from models.audit_log import AuditLog
from models.permission import Permission
from models.role import Role
from models.store import Store
from models.store_member import StoreMember
from models.store_qr_code import StoreQrCode
from models.store_setting import StoreSetting
from models.user import User
from models.user_role import UserRole
from utils.security import generate_opaque_token, hash_password


def _build_qr_target_url(store_slug: str, qr_token: str) -> str:
    frontend_url = os.getenv('FRONTEND_URL', 'http://localhost:5173').rstrip('/')
    return f"{frontend_url}/s/{store_slug}?qr={qr_token}"


def create_qr_for_store(store: Store, deactivate_existing: bool = True) -> StoreQrCode:
    if deactivate_existing:
        StoreQrCode.query.filter_by(store_id=store.id, is_active=True).update({'is_active': False})
    token = generate_opaque_token(16)
    qr = StoreQrCode(
        store_id=store.id,
        qr_token=token,
        target_url=_build_qr_target_url(store.slug, token),
        is_active=True,
    )
    db.session.add(qr)
    return qr


def get_store_profile(store_id: int):
    store = Store.query.get(store_id)
    if not store:
        return None
    return {
        "id": store.id,
        "slug": store.slug,
        "name": store.name,
        "email": store.email,
        "phone": store.phone,
        "address": store.address,
        "gst_number": store.gst_number,
        "currency": store.currency,
        "timezone": store.timezone,
        "status": store.status,
    }


def update_store_profile(store_id: int, actor_id: int, data: dict):
    store = Store.query.get(store_id)
    if not store:
        return None, "Store not found", 404
    store.name = data["name"]
    store.email = data["email"].lower()
    store.phone = data["phone"]
    store.address = data.get("address")
    store.gst_number = data.get("gst_number")
    store.timezone = data.get("timezone", store.timezone)
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="store.profile_updated",
            entity_type="store",
            entity_id=str(store_id),
        )
    )
    db.session.commit()
    return get_store_profile(store_id), None, 200


def get_store_settings(store_id: int):
    settings = StoreSetting.query.filter_by(store_id=store_id).first()
    if not settings:
        settings = StoreSetting(store_id=store_id)
        db.session.add(settings)
        db.session.commit()
    return {
        "allow_cash_payment": settings.allow_cash_payment,
        "allow_online_payment": settings.allow_online_payment,
        "allow_customer_printer_selection": settings.allow_customer_printer_selection,
        "auto_approve_paid_orders": settings.auto_approve_paid_orders,
        "auto_queue_cash_orders": settings.auto_queue_cash_orders,
        "retention_hours": settings.retention_hours,
    }


def update_store_settings(store_id: int, actor_id: int, data: dict):
    settings = StoreSetting.query.filter_by(store_id=store_id).first()
    if not settings:
        settings = StoreSetting(store_id=store_id)
        db.session.add(settings)
    settings.allow_cash_payment = data["allow_cash_payment"]
    settings.allow_online_payment = data["allow_online_payment"]
    settings.allow_customer_printer_selection = data["allow_customer_printer_selection"]
    settings.auto_approve_paid_orders = data["auto_approve_paid_orders"]
    settings.auto_queue_cash_orders = data.get("auto_queue_cash_orders", False)
    settings.retention_hours = data["retention_hours"]
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="store.settings_updated",
            entity_type="store_settings",
            entity_id=str(store_id),
        )
    )
    db.session.commit()
    return get_store_settings(store_id), None, 200


def _serialize_member(member: StoreMember):
    role_perms = {rp.permission.code for rp in member.role.role_permissions}
    custom = member.custom_permissions_json or {}
    effective = set(role_perms)
    for code, allowed in custom.items():
        if allowed:
            effective.add(code)
        else:
            effective.discard(code)
    return {
        "id": member.id,
        "user_id": member.user_id,
        "full_name": member.user.full_name,
        "email": member.user.email,
        "phone": member.user.phone,
        "role_code": member.role.code,
        "role_name": member.role.name,
        "is_active": member.is_active,
        "custom_permissions": custom,
        "effective_permissions": sorted(effective),
    }


def list_store_staff(store_id: int):
    members = StoreMember.query.filter_by(store_id=store_id).order_by(StoreMember.id.asc()).all()
    all_perms = [
        {"code": p.code, "module": p.module, "description": p.description}
        for p in Permission.query.order_by(Permission.module, Permission.code).all()
    ]
    return {
        "members": [_serialize_member(m) for m in members],
        "available_permissions": all_perms,
    }


def create_store_staff(store_id: int, actor_id: int, data: dict):
    if User.query.filter_by(email=data["email"].lower()).first():
        return None, "Email is already registered", 409

    role = Role.query.filter_by(code=data["role_code"]).first()
    if not role:
        return None, "Invalid role", 400

    user = User(
        email=data["email"].lower(),
        phone=data["phone"],
        password_hash=hash_password(data["password"]),
        full_name=data["full_name"],
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()

    db.session.add(UserRole(user_id=user.id, role_id=role.id, store_id=store_id))
    member = StoreMember(store_id=store_id, user_id=user.id, role_id=role.id, is_active=True)
    db.session.add(member)
    db.session.flush()

    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="staff.created",
            entity_type="store_member",
            entity_id=str(member.id),
            metadata_json={"role": role.code},
        )
    )
    db.session.commit()
    return _serialize_member(member), None, 201


def update_store_staff_permissions(store_id: int, member_id: int, actor_id: int, data: dict):
    member = StoreMember.query.filter_by(id=member_id, store_id=store_id).first()
    if not member:
        return None, "Staff member not found in this store", 404

    if member.role.code == "store_owner":
        return None, "Cannot modify Store Owner permissions", 400

    if data.get("role_code"):
        new_role = Role.query.filter_by(code=data["role_code"]).first()
        if not new_role:
            return None, "Invalid role", 400
        UserRole.query.filter_by(user_id=member.user_id, store_id=store_id).update({"role_id": new_role.id})
        member.role_id = new_role.id

    if data.get("is_active") is not None:
        member.is_active = data["is_active"]
        member.user.is_active = data["is_active"]

    if data.get("custom_permissions") is not None:
        valid_codes = {p.code for p in Permission.query.all()}
        filtered = {k: bool(v) for k, v in data["custom_permissions"].items() if k in valid_codes}
        member.custom_permissions_json = filtered

    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="staff.updated",
            entity_type="store_member",
            entity_id=str(member.id),
        )
    )
    db.session.commit()
    return _serialize_member(member), None, 200


def _serialize_qr(qr: StoreQrCode):
    return {
        "id": qr.id,
        "qr_token": qr.qr_token,
        "target_url": qr.target_url,
        "is_active": qr.is_active,
        "scan_count": qr.scan_count,
        "last_scanned_at": qr.last_scanned_at.isoformat() if qr.last_scanned_at else None,
        "created_at": qr.created_at.isoformat(),
    }


def list_store_qrs(store_id: int):
    qrs = StoreQrCode.query.filter_by(store_id=store_id).order_by(StoreQrCode.id.desc()).all()
    return [_serialize_qr(q) for q in qrs]


def regenerate_store_qr(store_id: int, actor_id: int):
    store = Store.query.get(store_id)
    if not store:
        return None, "Store not found", 404
    qr = create_qr_for_store(store, deactivate_existing=True)
    db.session.flush()
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="qr.regenerated",
            entity_type="store_qr_code",
            entity_id=str(qr.id),
        )
    )
    db.session.commit()
    return _serialize_qr(qr), None, 201


def toggle_store_qr(store_id: int, qr_id: int, actor_id: int):
    qr = StoreQrCode.query.filter_by(id=qr_id, store_id=store_id).first()
    if not qr:
        return None, "QR code not found in this store", 404
    qr.is_active = not qr.is_active
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="qr.toggled",
            entity_type="store_qr_code",
            entity_id=str(qr.id),
            metadata_json={"is_active": qr.is_active},
        )
    )
    db.session.commit()
    return _serialize_qr(qr), None, 200


def render_qr_image(store_id: int, qr_id: int, fmt: str = 'svg'):
    qr = StoreQrCode.query.filter_by(id=qr_id, store_id=store_id).first()
    if not qr:
        return None, None, "QR code not found"
    code = segno.make(qr.target_url, error='M')
    buf = io.BytesIO()
    if fmt == 'png':
        code.save(buf, kind='png', scale=8, border=2)
        buf.seek(0)
        return buf, 'image/png', None
    code.save(buf, kind='svg', scale=6, border=2, xmldecl=False)
    buf.seek(0)
    return buf, 'image/svg+xml', None


def resolve_public_store(slug: str, qr_token: str | None = None):
    store = Store.query.filter_by(slug=slug.lower(), status='active').first()
    if not store:
        return None, "Store not found or inactive", 404

    if qr_token:
        qr = StoreQrCode.query.filter_by(store_id=store.id, qr_token=qr_token, is_active=True).first()
        if not qr:
            return None, "QR code is invalid or deactivated", 404
        qr.scan_count += 1
        qr.last_scanned_at = datetime.now(timezone.utc)
        db.session.commit()

    from models.printer import Printer
    from services.document_service import get_supported_extensions
    from services.pricing_service import ensure_default_pricing

    ensure_default_pricing(store.id)
    enabled_printers = Printer.query.filter_by(store_id=store.id, is_enabled=True).all()

    if enabled_printers:
        supports_color = any(p.capabilities and p.capabilities.supports_color for p in enabled_printers)
        supports_duplex = any(p.capabilities and p.capabilities.supports_duplex for p in enabled_printers)
        sizes_set: set[str] = set()
        for p in enabled_printers:
            if p.capabilities and p.capabilities.supported_paper_sizes:
                sizes_set.update(p.capabilities.supported_paper_sizes)
        supported_paper_sizes = sorted(sizes_set) if sizes_set else ["A4"]
    else:
        supports_color = True
        supports_duplex = True
        supported_paper_sizes = ["A4", "A3"]

    settings = StoreSetting.query.filter_by(store_id=store.id).first()
    return {
        "store": {
            "id": store.id,
            "slug": store.slug,
            "name": store.name,
            "address": store.address,
            "phone": store.phone,
            "currency": store.currency,
        },
        "payment_methods": {
            "cash": settings.allow_cash_payment if settings else True,
            "online": settings.allow_online_payment if settings else True,
        },
        "allow_customer_printer_selection": settings.allow_customer_printer_selection if settings else False,
        "capabilities": {
            "supports_color": supports_color,
            "supports_duplex": supports_duplex,
            "supported_paper_sizes": supported_paper_sizes,
            "supported_formats": get_supported_extensions(),
        },
    }, None, 200
