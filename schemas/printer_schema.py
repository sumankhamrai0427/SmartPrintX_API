from marshmallow import Schema, fields, validate


class AgentRegisterSchema(Schema):
    pairing_code = fields.Str(required=True, validate=validate.Length(min=6, max=64))
    device_uid = fields.Str(required=True, validate=validate.Length(min=8, max=36))
    name = fields.Str(load_default=None, allow_none=True)
    hostname = fields.Str(required=True, validate=validate.Length(min=1, max=150))
    os_version = fields.Str(load_default="Windows", validate=validate.Length(max=120))
    agent_version = fields.Str(load_default="0.1.0", validate=validate.Length(max=40))


class PrinterHeartbeatItemSchema(Schema):
    physical_name = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    connection_status = fields.Str(
        required=True,
        validate=validate.OneOf(["online", "offline", "error", "unknown"]),
    )


class AgentHeartbeatSchema(Schema):
    agent_version = fields.Str(load_default=None, allow_none=True)
    printers = fields.List(fields.Nested(PrinterHeartbeatItemSchema), load_default=list)


class PrinterSyncItemSchema(Schema):
    physical_name = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    connection_status = fields.Str(
        load_default="online",
        validate=validate.OneOf(["online", "offline", "error", "unknown"]),
    )
    supports_color = fields.Bool(required=True)
    supports_duplex = fields.Bool(required=True)
    supports_borderless = fields.Bool(load_default=False)
    supported_paper_sizes = fields.List(fields.Str(), required=True)
    supported_resolutions = fields.List(fields.Str(), required=True)
    hardware_density_supported = fields.Bool(load_default=False)
    raw_capabilities_xml = fields.Str(load_default=None, allow_none=True)


class AgentPrintersSyncSchema(Schema):
    printers = fields.List(fields.Nested(PrinterSyncItemSchema), required=True)


class UpdatePrinterConfigSchema(Schema):
    display_name = fields.Str(required=True, validate=validate.Length(min=1, max=150))
    category = fields.Str(
        required=True,
        validate=validate.OneOf(["bw_laser", "colour_laser", "inkjet", "photo", "a3", "a4", "multifunction"]),
    )
    priority = fields.Int(required=True, validate=validate.Range(min=1, max=1000))
    is_default = fields.Bool(required=True)
    is_enabled = fields.Bool(required=True)
    default_paper_size = fields.Str(required=True, validate=validate.Length(min=2, max=20))
    default_orientation = fields.Str(required=True, validate=validate.OneOf(["portrait", "landscape"]))
    default_color_mode = fields.Str(required=True, validate=validate.OneOf(["bw", "color"]))
    default_duplex_mode = fields.Str(required=True, validate=validate.OneOf(["single", "long_edge", "short_edge"]))
    default_quality = fields.Str(required=True, validate=validate.OneOf(["draft", "normal", "high"]))
    density_mode = fields.Str(required=True, validate=validate.OneOf(["light", "normal", "dark"]))
    toner_save = fields.Bool(required=True)
    preprocessing_settings = fields.Dict(load_default=dict)
    customer_allowed_options = fields.Dict(load_default=dict)
