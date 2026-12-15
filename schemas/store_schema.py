from marshmallow import Schema, fields, validate


class UpdateStoreProfileSchema(Schema):
    name = fields.Str(required=True, validate=validate.Length(min=2, max=150))
    email = fields.Email(required=True)
    phone = fields.Str(required=True, validate=validate.Length(min=7, max=20))
    address = fields.Str(load_default=None, allow_none=True)
    gst_number = fields.Str(load_default=None, allow_none=True, validate=validate.Length(max=30))
    timezone = fields.Str(load_default='Asia/Kolkata', validate=validate.Length(min=2, max=64))


class UpdateStoreSettingsSchema(Schema):
    allow_cash_payment = fields.Bool(required=True)
    allow_online_payment = fields.Bool(required=True)
    allow_customer_printer_selection = fields.Bool(required=True)
    auto_approve_paid_orders = fields.Bool(required=True)
    auto_queue_cash_orders = fields.Bool(load_default=False)
    retention_hours = fields.Int(required=True, validate=validate.Range(min=1, max=720))


class CreateStaffSchema(Schema):
    full_name = fields.Str(required=True, validate=validate.Length(min=2, max=150))
    email = fields.Email(required=True)
    phone = fields.Str(required=True, validate=validate.Length(min=7, max=20))
    password = fields.Str(required=True, validate=validate.Length(min=8, max=128))
    role_code = fields.Str(
        required=True,
        validate=validate.OneOf(['store_manager', 'print_operator', 'cashier']),
    )


class UpdateStaffPermissionsSchema(Schema):
    is_active = fields.Bool(load_default=None)
    role_code = fields.Str(
        load_default=None,
        validate=validate.OneOf(['store_manager', 'print_operator', 'cashier']),
    )
    custom_permissions = fields.Dict(
        keys=fields.Str(),
        values=fields.Bool(),
        load_default=None,
    )
