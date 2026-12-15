from flask import Blueprint
from controller.queue_payment_controller import razorpay_webhook

webhook_bp = Blueprint('webhooks', __name__)

webhook_bp.add_url_rule('/razorpay', view_func=razorpay_webhook, methods=['POST'])
