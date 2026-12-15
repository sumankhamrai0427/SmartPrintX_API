from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class Printer(Model):
    __tablename__ = 'printers'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    agent_id = db.Column(PK_TYPE, db.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False)
    physical_name = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(150), nullable=False)
    category = db.Column(
        db.Enum('bw_laser', 'colour_laser', 'inkjet', 'photo', 'a3', 'a4', 'multifunction', name='printer_category'),
        nullable=False,
        default='bw_laser',
    )
    priority = db.Column(db.Integer, nullable=False, default=100)
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    connection_status = db.Column(
        db.Enum('online', 'offline', 'error', 'unknown', name='printer_conn_status'),
        nullable=False,
        default='unknown',
    )
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (db.UniqueConstraint('agent_id', 'physical_name', name='uq_agent_physical_printer'),)

    agent = db.relationship('Agent', back_populates='printers')
    capabilities = db.relationship('PrinterCapability', uselist=False, back_populates='printer', cascade='all, delete-orphan')
    configuration = db.relationship('PrinterConfiguration', uselist=False, back_populates='printer', cascade='all, delete-orphan')
