from flask import g, request
from schemas.auth_schema import LoginSchema, RefreshSchema, RegisterStoreSchema
from services.auth_service import (
    login_user,
    register_store_owner,
    revoke_refresh_token,
    rotate_refresh_token,
)
from utils.response import error_response, success_response

_register_schema = RegisterStoreSchema()
_login_schema = LoginSchema()
_refresh_schema = RefreshSchema()


def register_store():
    payload = _register_schema.load(request.get_json(silent=True) or {})
    result, err, code = register_store_owner(payload, ip_address=request.remote_addr)
    if err:
        return error_response(message=err, status_code=code)
    return success_response(data=result, message="Store registered successfully", status_code=201)


def login():
    payload = _login_schema.load(request.get_json(silent=True) or {})
    result, err, code = login_user(
        payload["email"],
        payload["password"],
        ip_address=request.remote_addr,
    )
    if err:
        return error_response(message=err, status_code=code)
    return success_response(data=result, message="Login successful", status_code=200)


def refresh():
    payload = _refresh_schema.load(request.get_json(silent=True) or {})
    result, err, code = rotate_refresh_token(payload["refresh_token"])
    if err:
        return error_response(message=err, status_code=code)
    return success_response(data=result, message="Token refreshed", status_code=200)


def logout():
    body = request.get_json(silent=True) or {}
    if body.get("refresh_token"):
        revoke_refresh_token(body["refresh_token"])
    return success_response(message="Logged out successfully", status_code=200)


def me():
    user = g.current_user
    return success_response(
        data={
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "phone": user.phone,
            "role": g.current_role,
            "store_id": g.store_id,
            "permissions": sorted(g.current_permissions),
        }
    )
