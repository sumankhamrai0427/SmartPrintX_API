from flask import Blueprint
from controller.auth_controller import login, logout, me, refresh, register_store
from middleware.auth_middleware import require_auth

auth_bp = Blueprint('auth', __name__)

auth_bp.add_url_rule('/register-store', view_func=register_store, methods=['POST'])
auth_bp.add_url_rule('/login', view_func=login, methods=['POST'])
auth_bp.add_url_rule('/refresh', view_func=refresh, methods=['POST'])
auth_bp.add_url_rule('/logout', view_func=require_auth()(logout), methods=['POST'])
auth_bp.add_url_rule('/me', view_func=require_auth()(me), methods=['GET'])
