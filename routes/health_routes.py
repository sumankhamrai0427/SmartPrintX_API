from flask import Blueprint, g
from sqlalchemy import text
from config.extensions import db
from middleware.auth_middleware import require_auth
from utils.response import success_response

health_bp = Blueprint('health', __name__)


@health_bp.get('/health')
def health_check():
    db_status = 'ok'
    try:
        db.session.execute(text('SELECT 1'))
    except Exception:
        db_status = 'unavailable'
    return success_response(data={'status': 'up', 'database': db_status})


@health_bp.get('/super-admin/ping')
@require_auth(roles=['super_admin'])
def super_admin_ping():
    return success_response(data={'scope': 'super_admin', 'user_id': g.current_user.id})


@health_bp.get('/store/ping')
@require_auth(roles=['store_owner', 'store_manager', 'print_operator', 'cashier'], require_store=True)
def store_ping():
    return success_response(data={'scope': 'store', 'store_id': g.store_id, 'role': g.current_role})
