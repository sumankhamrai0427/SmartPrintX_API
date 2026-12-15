from flask import g, request
from services.super_admin_service import (
    assign_store_subscription,
    get_or_update_system_settings,
    get_platform_dashboard,
    list_all_agents,
    list_all_stores,
    list_audit_logs,
    list_plans,
    purge_expired_documents,
    update_store_status,
)
from utils.response import error_response, success_response


def sa_dashboard():
    return success_response(data=get_platform_dashboard())


def sa_stores_list():
    return success_response(data=list_all_stores())


def sa_store_status(store_id: int):
    body = request.get_json(silent=True) or {}
    data, err, code = update_store_status(store_id, body.get("status", ""), g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Store status updated")


def sa_plans_list():
    return success_response(data=list_plans())


def sa_store_subscription(store_id: int):
    body = request.get_json(silent=True) or {}
    if not body.get("plan_id"):
        return error_response("plan_id is required", 400)
    data, err, code = assign_store_subscription(store_id, int(body["plan_id"]), g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Subscription assigned")


def sa_agents_list():
    return success_response(data=list_all_agents())


def sa_audit_logs():
    return success_response(data=list_audit_logs(store_id=None))


def sa_settings_get():
    return success_response(data=get_or_update_system_settings())


def sa_settings_put():
    body = request.get_json(silent=True) or {}
    return success_response(data=get_or_update_system_settings(data=body, actor_id=g.current_user.id), message="Settings saved")


def sa_maintenance_cleanup():
    return success_response(data=purge_expired_documents(), message="Retention cleanup completed")
