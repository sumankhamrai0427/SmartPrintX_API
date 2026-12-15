from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class PrinterConfiguration(Model):
    __tablename__ = 'printer_configurations'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    printer_id = db.Column(PK_TYPE, db.ForeignKey('printers.id', ondelete='CASCADE'), unique=True, nullable=False)
    default_paper_size = db.Column(db.String(20), nullable=False, default='A4')
    default_orientation = db.Column(db.Enum('portrait', 'landscape', name='printer_orientation'), nullable=False, default='portrait')
    default_color_mode = db.Column(db.Enum('bw', 'color', name='printer_color_mode'), nullable=False, default='bw')
    default_duplex_mode = db.Column(db.Enum('single', 'long_edge', 'short_edge', name='printer_duplex_mode'), nullable=False, default='single')
    default_quality = db.Column(db.Enum('draft', 'normal', 'high', name='printer_quality'), nullable=False, default='normal')
    density_mode = db.Column(db.Enum('light', 'normal', 'dark', name='printer_density'), nullable=False, default='normal')
    toner_save = db.Column(db.Boolean, nullable=False, default=False)
    preprocessing_settings_json = db.Column(db.JSON, nullable=True)
    customer_allowed_options_json = db.Column(db.JSON, nullable=True)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    printer = db.relationship('Printer', back_populates='configuration')
