from marshmallow import Schema, fields, validate


class RegisterStoreSchema(Schema):
    full_name = fields.Str(required=True, validate=validate.Length(min=2, max=150))
    email = fields.Email(required=True)
    phone = fields.Str(required=True, validate=validate.Length(min=7, max=20))
    password = fields.Str(required=True, validate=validate.Length(min=8, max=128))
    store_name = fields.Str(required=True, validate=validate.Length(min=2, max=150))
    store_slug = fields.Str(
        required=True,
        validate=validate.Regexp(r'^[a-z0-9-]+$', error='Slug must contain only lowercase letters, numbers, and hyphens'),
    )
    store_address = fields.Str(load_default=None, allow_none=True)


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=1))


class RefreshSchema(Schema):
    refresh_token = fields.Str(required=True, validate=validate.Length(min=10))
