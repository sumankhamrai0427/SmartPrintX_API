from flask import Blueprint
from controller.order_controller import (
    pricing_list,
    pricing_rule_create,
    pricing_rule_delete,
    pricing_rule_update,
)
from controller.queue_payment_controller import (
    store_audit_logs_list,
    store_job_assign_printer,
    store_job_cancel,
    store_job_reprint,
    store_job_retry,
    store_notification_read,
    store_notifications_list,
    store_order_approve,
    store_order_cash_paid,
    store_order_mark_delivered,
    store_order_mark_ready,
    store_order_refund,
    store_orders_list,
    store_queue_list,
    store_reports_overview,
)
from controller.printer_controller import (
    store_agent_pairing,
    store_agent_revoke,
    store_agents_list,
    store_printer_config_update,
    store_printers_list,
)
from controller.store_controller import (
    profile_get,
    profile_put,
    qr_download,
    qr_list,
    qr_regenerate,
    qr_toggle,
    settings_get,
    settings_put,
    staff_create,
    staff_list,
    staff_update,
)
from middleware.auth_middleware import require_auth

store_bp = Blueprint('store', __name__)

# Profile & Settings
store_bp.add_url_rule('/profile', view_func=require_auth(permissions=['store.manage'], require_store=True)(profile_get), methods=['GET'])
store_bp.add_url_rule('/profile', view_func=require_auth(permissions=['store.manage'], require_store=True)(profile_put), methods=['PUT'])
store_bp.add_url_rule('/settings', view_func=require_auth(permissions=['store.manage'], require_store=True)(settings_get), methods=['GET'])
store_bp.add_url_rule('/settings', view_func=require_auth(permissions=['store.manage'], require_store=True)(settings_put), methods=['PUT'])

# Staff Management & Custom Permissions
store_bp.add_url_rule('/staff', view_func=require_auth(permissions=['staff.manage'], require_store=True)(staff_list), methods=['GET'])
store_bp.add_url_rule('/staff', view_func=require_auth(permissions=['staff.manage'], require_store=True)(staff_create), methods=['POST'])
store_bp.add_url_rule('/staff/<int:member_id>/permissions', view_func=require_auth(permissions=['staff.manage'], require_store=True)(staff_update), methods=['PATCH'])

# QR Management
store_bp.add_url_rule('/qr', view_func=require_auth(permissions=['qr.view'], require_store=True)(qr_list), methods=['GET'])
store_bp.add_url_rule('/qr/regenerate', view_func=require_auth(permissions=['qr.manage'], require_store=True)(qr_regenerate), methods=['POST'])
store_bp.add_url_rule('/qr/<int:qr_id>/toggle', view_func=require_auth(permissions=['qr.manage'], require_store=True)(qr_toggle), methods=['PATCH'])
store_bp.add_url_rule('/qr/<int:qr_id>/download', view_func=require_auth(permissions=['qr.view'], require_store=True)(qr_download), methods=['GET'])

# Agents & Printers
store_bp.add_url_rule('/agents', view_func=require_auth(permissions=['printers.view'], require_store=True)(store_agents_list), methods=['GET'])
store_bp.add_url_rule('/agents/pairing-token', view_func=require_auth(permissions=['printers.manage'], require_store=True)(store_agent_pairing), methods=['POST'])
store_bp.add_url_rule('/agents/<int:agent_id>/revoke', view_func=require_auth(permissions=['printers.manage'], require_store=True)(store_agent_revoke), methods=['POST'])
store_bp.add_url_rule('/printers', view_func=require_auth(permissions=['printers.view'], require_store=True)(store_printers_list), methods=['GET'])
store_bp.add_url_rule('/printers/<int:printer_id>/config', view_func=require_auth(permissions=['printers.manage'], require_store=True)(store_printer_config_update), methods=['PUT'])

# Pricing
store_bp.add_url_rule('/pricing', view_func=require_auth(permissions=['pricing.manage'], require_store=True)(pricing_list), methods=['GET'])
store_bp.add_url_rule('/pricing/rules', view_func=require_auth(permissions=['pricing.manage'], require_store=True)(pricing_rule_create), methods=['POST'])
store_bp.add_url_rule('/pricing/rules/<int:rule_id>', view_func=require_auth(permissions=['pricing.manage'], require_store=True)(pricing_rule_update), methods=['PUT'])
store_bp.add_url_rule('/pricing/rules/<int:rule_id>', view_func=require_auth(permissions=['pricing.manage'], require_store=True)(pricing_rule_delete), methods=['DELETE'])

# Orders, Print Queue, Payments, Reports & Audit
store_bp.add_url_rule('/orders', view_func=require_auth(permissions=['orders.view'], require_store=True)(store_orders_list), methods=['GET'])
store_bp.add_url_rule('/orders/<int:order_id>/approve', view_func=require_auth(permissions=['orders.manage'], require_store=True)(store_order_approve), methods=['POST'])
store_bp.add_url_rule('/orders/<int:order_id>/mark-cash-paid', view_func=require_auth(permissions=['payments.cash'], require_store=True)(store_order_cash_paid), methods=['POST'])
store_bp.add_url_rule('/orders/<int:order_id>/mark-ready', view_func=require_auth(permissions=['orders.manage'], require_store=True)(store_order_mark_ready), methods=['POST'])
store_bp.add_url_rule('/orders/<int:order_id>/mark-delivered', view_func=require_auth(permissions=['orders.manage'], require_store=True)(store_order_mark_delivered), methods=['POST'])
store_bp.add_url_rule('/orders/<int:order_id>/refund', view_func=require_auth(permissions=['orders.refund'], require_store=True)(store_order_refund), methods=['POST'])

store_bp.add_url_rule('/queue', view_func=require_auth(permissions=['jobs.view'], require_store=True)(store_queue_list), methods=['GET'])
store_bp.add_url_rule('/jobs/<int:job_id>/assign-printer', view_func=require_auth(permissions=['jobs.manage'], require_store=True)(store_job_assign_printer), methods=['POST'])
store_bp.add_url_rule('/jobs/<int:job_id>/retry', view_func=require_auth(permissions=['jobs.manage'], require_store=True)(store_job_retry), methods=['POST'])
store_bp.add_url_rule('/jobs/<int:job_id>/reprint', view_func=require_auth(permissions=['jobs.reprint'], require_store=True)(store_job_reprint), methods=['POST'])
store_bp.add_url_rule('/jobs/<int:job_id>/cancel', view_func=require_auth(permissions=['jobs.manage'], require_store=True)(store_job_cancel), methods=['POST'])

store_bp.add_url_rule('/reports/overview', view_func=require_auth(permissions=['reports.view'], require_store=True)(store_reports_overview), methods=['GET'])
store_bp.add_url_rule('/notifications', view_func=require_auth(require_store=True)(store_notifications_list), methods=['GET'])
store_bp.add_url_rule('/notifications/<int:notif_id>/read', view_func=require_auth(require_store=True)(store_notification_read), methods=['POST'])
store_bp.add_url_rule('/audit-logs', view_func=require_auth(permissions=['audit.view'], require_store=True)(store_audit_logs_list), methods=['GET'])
