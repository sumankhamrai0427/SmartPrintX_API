from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class SubscriptionPlan(Model):
    __tablename__ = 'subscription_plans'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    monthly_price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    max_printers = db.Column(db.Integer, nullable=False, default=2)
    max_agents = db.Column(db.Integer, nullable=False, default=1)
    max_storage_mb = db.Column(db.Integer, nullable=False, default=1024)
    max_monthly_jobs = db.Column(db.Integer, nullable=False, default=500)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
