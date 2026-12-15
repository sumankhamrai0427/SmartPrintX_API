from functools import wraps
from flask import g
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request
from models.user import User
from utils.response import error_response


def require_auth(roles=None, permissions=None, require_store=False):
    """Enforce JWT auth, optional role/permission checks, and store tenant isolation."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user_id = int(get_jwt_identity())
            claims = get_jwt()

            user = User.query.get(user_id)
            if not user or not user.is_active:
                return error_response(message="Account is inactive or not found", status_code=401)

            user_role = claims.get("role")
            user_perms = set(claims.get("permissions", []))
            store_id = claims.get("store_id")

            if roles and user_role not in roles:
                return error_response(message="Insufficient role privileges", status_code=403)

            if permissions and user_role != "super_admin":
                missing = [p for p in permissions if p not in user_perms]
                if missing:
                    return error_response(
                        message="Missing required permission",
                        status_code=403,
                        errors={"missing_permissions": missing},
                    )

            if require_store and not store_id:
                return error_response(message="Store context required", status_code=403)

            g.current_user = user
            g.current_role = user_role
            g.current_permissions = user_perms
            g.store_id = store_id
            return fn(*args, **kwargs)

        return wrapper

    return decorator
