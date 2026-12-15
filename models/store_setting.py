from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class StoreSetting(Model):
    __tablename__ = 'store_settings'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), unique=True, nullable=False)
    allow_cash_payment = db.Column(db.Boolean, nullable=False, default=True)
    allow_online_payment = db.Column(db.Boolean, nullable=False, default=True)
    allow_customer_printer_selection = db.Column(db.Boolean, nullable=False, default=False)
    auto_approve_paid_orders = db.Column(db.Boolean, nullable=False, default=True)
    auto_queue_cash_orders = db.Column(db.Boolean, nullable=False, default=False)
    retention_hours = db.Column(db.Integer, nullable=False, default=24)
    settings_json = db.Column(db.JSON, nullable=True)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    store = db.relationship('Store', back_populates='settings')
