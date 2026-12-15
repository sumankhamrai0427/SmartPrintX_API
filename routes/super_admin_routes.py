from flask import Blueprint
from controller.super_admin_controller import (
    sa_agents_list,
    sa_audit_logs,
    sa_dashboard,
    sa_maintenance_cleanup,
    sa_plans_list,
    sa_settings_get,
    sa_settings_put,
    sa_store_status,
    sa_store_subscription,
    sa_stores_list,
)
from middleware.auth_middleware import require_auth

super_admin_bp = Blueprint('super_admin', __name__)

super_admin_bp.add_url_rule('/dashboard', view_func=require_auth(roles=['super_admin'])(sa_dashboard), methods=['GET'])
super_admin_bp.add_url_rule('/stores', view_func=require_auth(roles=['super_admin'])(sa_stores_list), methods=['GET'])
super_admin_bp.add_url_rule('/stores/<int:store_id>/status', view_func=require_auth(roles=['super_admin'])(sa_store_status), methods=['PATCH'])
super_admin_bp.add_url_rule('/plans', view_func=require_auth(roles=['super_admin'])(sa_plans_list), methods=['GET'])
super_admin_bp.add_url_rule('/stores/<int:store_id>/subscription', view_func=require_auth(roles=['super_admin'])(sa_store_subscription), methods=['PATCH'])
super_admin_bp.add_url_rule('/agents', view_func=require_auth(roles=['super_admin'])(sa_agents_list), methods=['GET'])
super_admin_bp.add_url_rule('/audit-logs', view_func=require_auth(roles=['super_admin'])(sa_audit_logs), methods=['GET'])
super_admin_bp.add_url_rule('/settings', view_func=require_auth(roles=['super_admin'])(sa_settings_get), methods=['GET'])
super_admin_bp.add_url_rule('/settings', view_func=require_auth(roles=['super_admin'])(sa_settings_put), methods=['PUT'])
super_admin_bp.add_url_rule('/maintenance/cleanup', view_func=require_auth(roles=['super_admin'])(sa_maintenance_cleanup), methods=['POST'])
