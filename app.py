import os
from flask import Flask
from flask_cors import CORS

from app_config import Config
from config.database import seed_reference_data
from config.extensions import db, jwt, migrate, socketio
from middleware.error_handler import register_error_handlers
from utils.response import error_response

# Import all models so SQLAlchemy / Flask-Migrate discovers them
from models.user import User  # noqa: F401
from models.role import Role  # noqa: F401
from models.permission import Permission  # noqa: F401
from models.role_permission import RolePermission  # noqa: F401
from models.user_role import UserRole  # noqa: F401
from models.refresh_token import RefreshToken  # noqa: F401
from models.subscription_plan import SubscriptionPlan  # noqa: F401
from models.store import Store  # noqa: F401
from models.store_setting import StoreSetting  # noqa: F401
from models.store_member import StoreMember  # noqa: F401
from models.store_qr_code import StoreQrCode  # noqa: F401
from models.agent import Agent  # noqa: F401
from models.agent_token import AgentToken  # noqa: F401
from models.agent_pairing_token import AgentPairingToken  # noqa: F401
from models.printer import Printer  # noqa: F401
from models.printer_capability import PrinterCapability  # noqa: F401
from models.printer_configuration import PrinterConfiguration  # noqa: F401
from models.paper_type import PaperType  # noqa: F401
from models.pricing_profile import PricingProfile  # noqa: F401
from models.pricing_rule import PricingRule  # noqa: F401
from models.print_service import PrintService  # noqa: F401
from models.customer_profile import CustomerProfile  # noqa: F401
from models.uploaded_file import UploadedFile  # noqa: F401
from models.print_order import PrintOrder  # noqa: F401
from models.print_order_item import PrintOrderItem  # noqa: F401
from models.print_job import PrintJob  # noqa: F401
from models.print_job_log import PrintJobAttempt, PrintJobLog  # noqa: F401
from models.payment import Payment, PaymentWebhook, Refund  # noqa: F401
from models.system_models import Notification, StoreSubscription, SystemSetting  # noqa: F401
from models.audit_log import AuditLog  # noqa: F401

# Route Blueprints
from routes.agent_routes import agent_bp
from routes.auth_routes import auth_bp
from routes.health_routes import health_bp
from routes.public_routes import public_bp
from routes.store_routes import store_bp
from routes.super_admin_routes import super_admin_bp
from routes.webhook_routes import webhook_bp


def create_app(config_class=Config):
    """Application factory; also instantiated at module level for Flask CLI & Gunicorn."""
    flask_app = Flask(__name__)
    flask_app.config.from_object(config_class)

    db.init_app(flask_app)
    migrate.init_app(flask_app, db)
    jwt.init_app(flask_app)
    socketio.init_app(flask_app)

    CORS(flask_app, resources={r"/api/*": {"origins": flask_app.config["CORS_ORIGINS"]}})

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return error_response(message="Token has expired", status_code=401)

    @jwt.invalid_token_loader
    def invalid_token_callback(_error):
        return error_response(message="Invalid token", status_code=401)

    @jwt.unauthorized_loader
    def missing_token_callback(_error):
        return error_response(message="Authorization token is missing", status_code=401)

    register_error_handlers(flask_app)

    # Register all route blueprints here
    flask_app.register_blueprint(health_bp, url_prefix='/api/v1')
    flask_app.register_blueprint(auth_bp, url_prefix='/api/v1/auth')
    flask_app.register_blueprint(store_bp, url_prefix='/api/v1/store')
    flask_app.register_blueprint(public_bp, url_prefix='/api/v1/public')
    flask_app.register_blueprint(agent_bp, url_prefix='/api/v1/agent')
    flask_app.register_blueprint(super_admin_bp, url_prefix='/api/v1/super-admin')
    flask_app.register_blueprint(webhook_bp, url_prefix='/api/v1/webhooks')

    os.makedirs(flask_app.config['LOCAL_STORAGE_PATH'], exist_ok=True)
    os.makedirs(os.path.join(os.path.dirname(__file__), 'logs'), exist_ok=True)

    return flask_app


app = create_app()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_reference_data()
    socketio.run(app, host='0.0.0.0', port=Config.PORT, debug=Config.DEBUG)
