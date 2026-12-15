from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class PrinterCapability(Model):
    __tablename__ = 'printer_capabilities'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    printer_id = db.Column(PK_TYPE, db.ForeignKey('printers.id', ondelete='CASCADE'), unique=True, nullable=False)
    supports_color = db.Column(db.Boolean, nullable=False, default=False)
    supports_duplex = db.Column(db.Boolean, nullable=False, default=False)
    supports_borderless = db.Column(db.Boolean, nullable=False, default=False)
    supported_paper_sizes = db.Column(db.JSON, nullable=False)
    supported_resolutions = db.Column(db.JSON, nullable=False)
    hardware_density_supported = db.Column(db.Boolean, nullable=False, default=False)
    raw_capabilities_xml = db.Column(db.Text, nullable=True)
    synced_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    printer = db.relationship('Printer', back_populates='capabilities')
