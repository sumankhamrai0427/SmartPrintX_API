from datetime import datetime, timedelta, timezone
from flask import current_app
from flask_jwt_extended import create_access_token
from config.extensions import db
from models.audit_log import AuditLog
from models.refresh_token import RefreshToken
from models.role import Role
from models.store import Store
from models.store_member import StoreMember
from models.store_setting import StoreSetting
from models.user import User
from models.user_role import UserRole
from utils.security import generate_opaque_token, hash_password, hash_token, verify_password


def _resolve_user_context(user: User):
    """Load user's primary role, store_id, and effective permissions."""
    user_role = UserRole.query.filter_by(user_id=user.id).first()
    if not user_role:
        return None, None, []

    role = Role.query.get(user_role.role_id)
    role_code = role.code if role else None
    store_id = user_role.store_id

    perms = {rp.permission.code for rp in role.role_permissions} if role else set()
    if store_id:
        member = StoreMember.query.filter_by(store_id=store_id, user_id=user.id, is_active=True).first()
        if member and isinstance(member.custom_permissions_json, dict):
            for perm_code, allowed in member.custom_permissions_json.items():
                if allowed:
                    perms.add(perm_code)
                else:
                    perms.discard(perm_code)

    return role_code, store_id, sorted(perms)


def _issue_tokens(user: User):
    role_code, store_id, permissions = _resolve_user_context(user)
    claims = {
        "role": role_code,
        "store_id": store_id,
        "permissions": permissions,
    }
    access_token = create_access_token(identity=str(user.id), additional_claims=claims)

    raw_refresh = generate_opaque_token(40)
    expires_delta = current_app.config["JWT_REFRESH_TOKEN_EXPIRES"]
    expires_at = datetime.now(timezone.utc) + expires_delta
    db.session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            expires_at=expires_at,
        )
    )
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "phone": user.phone,
            "role": role_code,
            "store_id": store_id,
            "permissions": permissions,
        },
    }


def register_store_owner(data: dict, ip_address: str | None = None):
    """Create a new Store Owner user, Store, StoreSetting, and StoreMember atomically."""
    if User.query.filter_by(email=data["email"].lower()).first():
        return None, "Email is already registered", 409
    if Store.query.filter_by(slug=data["store_slug"].lower()).first():
        return None, "Store slug is already taken", 409

    owner_role = Role.query.filter_by(code="store_owner").first()
    if not owner_role:
        return None, "System roles not initialized", 500

    user = User(
        email=data["email"].lower(),
        phone=data["phone"],
        password_hash=hash_password(data["password"]),
        full_name=data["full_name"],
        is_active=True,
    )
    db.session.add(user)
    db.session.flush()

    store = Store(
        slug=data["store_slug"].lower(),
        name=data["store_name"],
        owner_user_id=user.id,
        email=data["email"].lower(),
        phone=data["phone"],
        address=data.get("store_address"),
        status="active",
    )
    db.session.add(store)
    db.session.flush()

    db.session.add(StoreSetting(store_id=store.id))
    from services.store_service import create_qr_for_store
    create_qr_for_store(store, deactivate_existing=False)
    db.session.add(UserRole(user_id=user.id, role_id=owner_role.id, store_id=store.id))
    db.session.add(StoreMember(store_id=store.id, user_id=user.id, role_id=owner_role.id, is_active=True))
    db.session.add(
        AuditLog(
            store_id=store.id,
            actor_user_id=user.id,
            action="store.registered",
            entity_type="store",
            entity_id=str(store.id),
            ip_address=ip_address,
        )
    )

    tokens = _issue_tokens(user)
    tokens["store"] = {"id": store.id, "slug": store.slug, "name": store.name}
    db.session.commit()
    return tokens, None, 201


def login_user(email: str, password: str, ip_address: str | None = None):
    """Authenticate user credentials and return JWT + rotated refresh token."""
    user = User.query.filter_by(email=email.lower()).first()
    if not user or not verify_password(password, user.password_hash):
        return None, "Invalid email or password", 401
    if not user.is_active:
        return None, "Account is disabled", 403

    user.last_login_at = datetime.now(timezone.utc)
    tokens = _issue_tokens(user)
    db.session.add(
        AuditLog(
            store_id=tokens["user"]["store_id"],
            actor_user_id=user.id,
            action="auth.login",
            entity_type="user",
            entity_id=str(user.id),
            ip_address=ip_address,
        )
    )
    db.session.commit()
    return tokens, None, 200


def rotate_refresh_token(raw_refresh_token: str):
    """Validate refresh token, revoke it, and issue a fresh token pair."""
    token_hash = hash_token(raw_refresh_token)
    record = RefreshToken.query.filter_by(token_hash=token_hash).first()
    now = datetime.now(timezone.utc)
    if not record or record.revoked_at is not None:
        return None, "Invalid or revoked refresh token", 401

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        return None, "Refresh token has expired", 401

    user = User.query.get(record.user_id)
    if not user or not user.is_active:
        return None, "Account is inactive", 401

    record.revoked_at = now
    tokens = _issue_tokens(user)
    db.session.commit()
    return tokens, None, 200


def revoke_refresh_token(raw_refresh_token: str):
    """Revoke a refresh token on logout."""
    token_hash = hash_token(raw_refresh_token)
    record = RefreshToken.query.filter_by(token_hash=token_hash, revoked_at=None).first()
    if record:
        record.revoked_at = datetime.now(timezone.utc)
        db.session.commit()
