from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class CustomerProfile(Model):
    __tablename__ = 'customer_profiles'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(PK_TYPE, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    name = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    email = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
