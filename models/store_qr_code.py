from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class StoreQrCode(Model):
    __tablename__ = 'store_qr_codes'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    qr_token = db.Column(db.String(64), unique=True, nullable=False)
    target_url = db.Column(db.String(500), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    scan_count = db.Column(db.BigInteger, nullable=False, default=0)
    last_scanned_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    store = db.relationship('Store')
