from flask import Blueprint
from controller.printer_controller import (
    agent_heartbeat,
    agent_printers_sync,
    agent_register,
    agent_token_rotate,
)
from controller.queue_payment_controller import (
    agent_job_download_url,
    agent_job_file_download,
    agent_job_status_update,
    agent_jobs_poll,
)
from middleware.agent_auth_middleware import require_agent_auth

agent_bp = Blueprint('agent', __name__)

agent_bp.add_url_rule('/register', view_func=agent_register, methods=['POST'])
agent_bp.add_url_rule('/heartbeat', view_func=require_agent_auth(agent_heartbeat), methods=['POST'])
agent_bp.add_url_rule('/printers/sync', view_func=require_agent_auth(agent_printers_sync), methods=['POST'])
agent_bp.add_url_rule('/token/rotate', view_func=require_agent_auth(agent_token_rotate), methods=['POST'])
agent_bp.add_url_rule('/jobs/poll', view_func=require_agent_auth(agent_jobs_poll), methods=['POST'])
agent_bp.add_url_rule('/jobs/<int:job_id>/download-url', view_func=require_agent_auth(agent_job_download_url), methods=['GET'])
agent_bp.add_url_rule('/jobs/<int:job_id>/file', view_func=agent_job_file_download, methods=['GET'])
agent_bp.add_url_rule('/jobs/<int:job_id>/status', view_func=require_agent_auth(agent_job_status_update), methods=['POST'])
