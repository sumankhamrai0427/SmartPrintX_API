from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class RefreshToken(Model):
    __tablename__ = 'refresh_tokens'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(PK_TYPE, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    user = db.relationship('User', back_populates='refresh_tokens')
