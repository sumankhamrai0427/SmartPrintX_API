from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class PrintOrder(Model):
    __tablename__ = 'print_orders'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    customer_id = db.Column(PK_TYPE, db.ForeignKey('customer_profiles.id', ondelete='SET NULL'), nullable=True)
    order_number = db.Column(db.String(32), unique=True, nullable=False)
    tracking_token = db.Column(db.String(36), unique=True, nullable=False)
    status = db.Column(
        db.Enum('pending_payment', 'paid', 'processing', 'ready', 'delivered', 'cancelled', 'refunded', name='order_status'),
        nullable=False,
        default='pending_payment',
    )
    payment_method = db.Column(db.Enum('razorpay', 'cash', 'upi_manual', name='order_pay_method'), nullable=False, default='cash')
    payment_status = db.Column(db.Enum('unpaid', 'pending', 'paid', 'failed', 'refunded', name='order_pay_status'), nullable=False, default='unpaid')
    subtotal_amount = db.Column(db.Numeric(10, 2), nullable=False)
    service_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    total_amount = db.Column(db.Numeric(10, 2), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    customer = db.relationship('CustomerProfile')
    items = db.relationship('PrintOrderItem', back_populates='order', cascade='all, delete-orphan')
