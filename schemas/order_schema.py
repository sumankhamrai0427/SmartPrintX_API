from marshmallow import Schema, fields, validate


class PricingRuleSchema(Schema):
    paper_size = fields.Str(required=True, validate=validate.Length(min=2, max=20))
    color_mode = fields.Str(required=True, validate=validate.OneOf(["bw", "color"]))
    duplex_mode = fields.Str(required=True, validate=validate.OneOf(["single", "double"]))
    quality = fields.Str(load_default="normal", validate=validate.OneOf(["draft", "normal", "high"]))
    rate_per_page_side = fields.Decimal(required=True, as_string=True, places=2)
    sheet_surcharge = fields.Decimal(load_default="0.00", as_string=True, places=2)
    is_active = fields.Bool(load_default=True)


class OrderItemInputSchema(Schema):
    file_id = fields.Int(required=True)
    upload_token = fields.Str(required=True)
    paper_size = fields.Str(load_default="A4", validate=validate.Length(min=2, max=20))
    color_mode = fields.Str(load_default="bw", validate=validate.OneOf(["bw", "color"]))
    duplex_mode = fields.Str(load_default="single", validate=validate.OneOf(["single", "long_edge", "short_edge"]))
    orientation = fields.Str(load_default="portrait", validate=validate.OneOf(["portrait", "landscape"]))
    quality = fields.Str(load_default="normal", validate=validate.OneOf(["draft", "normal", "high"]))
    copies = fields.Int(load_default=1, validate=validate.Range(min=1, max=500))
    page_range = fields.Str(load_default="all", validate=validate.Length(max=100))
    pages_per_sheet = fields.Int(load_default=1, validate=validate.OneOf([1, 2, 4]))
    scaling_mode = fields.Str(load_default="fit", validate=validate.OneOf(["fit", "actual"]))
    collate = fields.Bool(load_default=True)


class QuoteRequestSchema(Schema):
    items = fields.List(fields.Nested(OrderItemInputSchema), required=True, validate=validate.Length(min=1, max=20))


class CreateOrderSchema(Schema):
    customer_name = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=120))
    customer_phone = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=20))
    payment_method = fields.Str(load_default="cash", validate=validate.OneOf(["cash", "razorpay", "upi_manual"]))
    items = fields.List(fields.Nested(OrderItemInputSchema), required=True, validate=validate.Length(min=1, max=20))
