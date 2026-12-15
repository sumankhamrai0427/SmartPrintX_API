from flask import g, request, send_file
from schemas.store_schema import (
    CreateStaffSchema,
    UpdateStaffPermissionsSchema,
    UpdateStoreProfileSchema,
    UpdateStoreSettingsSchema,
)
from services.store_service import (
    create_store_staff,
    get_store_profile,
    get_store_settings,
    list_store_qrs,
    list_store_staff,
    regenerate_store_qr,
    render_qr_image,
    resolve_public_store,
    toggle_store_qr,
    update_store_profile,
    update_store_settings,
    update_store_staff_permissions,
)
from utils.response import error_response, success_response

_profile_schema = UpdateStoreProfileSchema()
_settings_schema = UpdateStoreSettingsSchema()
_create_staff_schema = CreateStaffSchema()
_update_staff_schema = UpdateStaffPermissionsSchema()


def profile_get():
    data = get_store_profile(g.store_id)
    if not data:
        return error_response("Store not found", 404)
    return success_response(data=data)


def profile_put():
    payload = _profile_schema.load(request.get_json(silent=True) or {})
    data, err, code = update_store_profile(g.store_id, g.current_user.id, payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Store profile updated")


def settings_get():
    return success_response(data=get_store_settings(g.store_id))


def settings_put():
    payload = _settings_schema.load(request.get_json(silent=True) or {})
    data, err, code = update_store_settings(g.store_id, g.current_user.id, payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Store settings updated")


def staff_list():
    return success_response(data=list_store_staff(g.store_id))


def staff_create():
    payload = _create_staff_schema.load(request.get_json(silent=True) or {})
    data, err, code = create_store_staff(g.store_id, g.current_user.id, payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Staff member created", status_code=201)


def staff_update(member_id: int):
    payload = _update_staff_schema.load(request.get_json(silent=True) or {})
    data, err, code = update_store_staff_permissions(g.store_id, member_id, g.current_user.id, payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Staff member updated")


def qr_list():
    return success_response(data=list_store_qrs(g.store_id))


def qr_regenerate():
    data, err, code = regenerate_store_qr(g.store_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="QR code regenerated", status_code=201)


def qr_toggle(qr_id: int):
    data, err, code = toggle_store_qr(g.store_id, qr_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="QR status updated")


def qr_download(qr_id: int):
    fmt = request.args.get('format', 'svg').lower()
    if fmt not in ('png', 'svg'):
        return error_response("Format must be 'png' or 'svg'", 400)
    buf, mimetype, err = render_qr_image(g.store_id, qr_id, fmt)
    if err:
        return error_response(err, 404)
    return send_file(buf, mimetype=mimetype, as_attachment=True, download_name=f"smartprintx-qr-{qr_id}.{fmt}")


def public_store_resolve(slug: str):
    qr_token = request.args.get('qr')
    data, err, code = resolve_public_store(slug, qr_token=qr_token)
    if err:
        return error_response(err, code)
    return success_response(data=data)
