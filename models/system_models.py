from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class Notification(Model):
    __tablename__ = 'notifications'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=True)
    user_id = db.Column(PK_TYPE, nullable=True)
    order_id = db.Column(PK_TYPE, nullable=True)
    event_type = db.Column(db.String(60), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class StoreSubscription(Model):
    __tablename__ = 'store_subscriptions'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    plan_id = db.Column(PK_TYPE, db.ForeignKey('subscription_plans.id'), nullable=False)
    status = db.Column(db.Enum('trial', 'active', 'past_due', 'cancelled', name='sub_status'), nullable=False, default='active')
    starts_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    ends_at = db.Column(db.DateTime, nullable=False)

    store = db.relationship('Store')
    plan = db.relationship('SubscriptionPlan')


class SystemSetting(Model):
    __tablename__ = 'system_settings'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value_json = db.Column(db.JSON, nullable=False)
    updated_by = db.Column(PK_TYPE, nullable=True)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
