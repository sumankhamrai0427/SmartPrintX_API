from flask import Blueprint
from controller.order_controller import (
    public_order_create,
    public_order_track,
    public_preview,
    public_quote,
    public_upload,
)
from controller.queue_payment_controller import public_razorpay_order, public_razorpay_verify
from controller.store_controller import public_store_resolve

public_bp = Blueprint('public', __name__)

public_bp.add_url_rule('/stores/<string:slug>', view_func=public_store_resolve, methods=['GET'])
public_bp.add_url_rule('/stores/<string:slug>/upload', view_func=public_upload, methods=['POST'])
public_bp.add_url_rule('/stores/<string:slug>/files/<int:file_id>/preview', view_func=public_preview, methods=['GET'])
public_bp.add_url_rule('/stores/<string:slug>/quote', view_func=public_quote, methods=['POST'])
public_bp.add_url_rule('/stores/<string:slug>/orders', view_func=public_order_create, methods=['POST'])
public_bp.add_url_rule('/stores/<string:slug>/orders/<string:order_number>/track', view_func=public_order_track, methods=['GET'])
public_bp.add_url_rule('/stores/<string:slug>/orders/<string:order_number>/razorpay-order', view_func=public_razorpay_order, methods=['POST'])
public_bp.add_url_rule('/stores/<string:slug>/orders/<string:order_number>/verify-payment', view_func=public_razorpay_verify, methods=['POST'])
