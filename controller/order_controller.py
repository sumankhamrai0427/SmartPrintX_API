from flask import g, request, send_file
from models.store import Store
from schemas.order_schema import CreateOrderSchema, PricingRuleSchema, QuoteRequestSchema
from services.document_service import ingest_uploaded_file, render_preview_png
from services.order_service import compute_order_quote, create_customer_order, track_customer_order
from services.pricing_service import delete_pricing_rule, list_store_pricing, upsert_pricing_rule
from utils.response import error_response, success_response

_rule_schema = PricingRuleSchema()
_quote_schema = QuoteRequestSchema()
_order_schema = CreateOrderSchema()


# --- Store Admin Pricing ---

def pricing_list():
    return success_response(data=list_store_pricing(g.store_id))


def pricing_rule_create():
    payload = _rule_schema.load(request.get_json(silent=True) or {})
    data, err, code = upsert_pricing_rule(g.store_id, g.current_user.id, payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Pricing rule created", status_code=201)


def pricing_rule_update(rule_id: int):
    payload = _rule_schema.load(request.get_json(silent=True) or {})
    data, err, code = upsert_pricing_rule(g.store_id, g.current_user.id, payload, rule_id=rule_id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Pricing rule updated")


def pricing_rule_delete(rule_id: int):
    data, err, code = delete_pricing_rule(g.store_id, rule_id, g.current_user.id)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Pricing rule deleted")


# --- Public Zero-Login Customer Printing ---

def public_upload(slug: str):
    store = Store.query.filter_by(slug=slug.lower(), status="active").first()
    if not store:
        return error_response("Store not found or inactive", 404)
    file_obj = request.files.get("file")
    data, err, code = ingest_uploaded_file(store.id, file_obj)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="File uploaded", status_code=201)


def public_preview(slug: str, file_id: int):
    store = Store.query.filter_by(slug=slug.lower(), status="active").first()
    if not store:
        return error_response("Store not found or inactive", 404)
    token = request.args.get("token") or request.headers.get("X-Upload-Token", "")
    page = int(request.args.get("page", 1))
    buf, err, code = render_preview_png(store.id, file_id, token, page=page)
    if err:
        return error_response(err, code)
    return send_file(buf, mimetype="image/png")


def public_quote(slug: str):
    payload = _quote_schema.load(request.get_json(silent=True) or {})
    data, err, code = compute_order_quote(slug, payload["items"])
    if err:
        return error_response(err, code)
    return success_response(data=data)


def public_order_create(slug: str):
    payload = _order_schema.load(request.get_json(silent=True) or {})
    data, err, code = create_customer_order(slug, payload)
    if err:
        return error_response(err, code)
    return success_response(data=data, message="Order created", status_code=201)


def public_order_track(slug: str, order_number: str):
    token = request.headers.get("X-Order-Token") or request.args.get("token", "")
    data, err, code = track_customer_order(slug, order_number, token)
    if err:
        return error_response(err, code)
    return success_response(data=data)
