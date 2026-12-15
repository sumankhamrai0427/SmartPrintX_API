from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class Payment(Model):
    __tablename__ = 'payments'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    order_id = db.Column(PK_TYPE, db.ForeignKey('print_orders.id', ondelete='CASCADE'), nullable=False)
    provider = db.Column(db.Enum('razorpay', 'cash', 'upi_manual', name='payment_provider'), nullable=False)
    provider_order_id = db.Column(db.String(100), unique=True, nullable=True)
    provider_payment_id = db.Column(db.String(100), unique=True, nullable=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    currency = db.Column(db.String(3), nullable=False, default='INR')
    status = db.Column(db.Enum('created', 'authorized', 'captured', 'failed', 'refunded', name='pay_tx_status'), nullable=False, default='created')
    verified_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class PaymentWebhook(Model):
    __tablename__ = 'payment_webhooks'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    provider = db.Column(db.String(40), nullable=False)
    event_id = db.Column(db.String(120), unique=True, nullable=False)
    event_type = db.Column(db.String(100), nullable=False)
    payload_json = db.Column(db.JSON, nullable=False)
    signature_valid = db.Column(db.Boolean, nullable=False)
    processed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class Refund(Model):
    __tablename__ = 'refunds'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    payment_id = db.Column(PK_TYPE, db.ForeignKey('payments.id', ondelete='CASCADE'), nullable=False)
    provider_refund_id = db.Column(db.String(100), unique=True, nullable=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    status = db.Column(db.Enum('pending', 'processed', 'failed', name='refund_status'), nullable=False, default='processed')
    initiated_by = db.Column(PK_TYPE, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
