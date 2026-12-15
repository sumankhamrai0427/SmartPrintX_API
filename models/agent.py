from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class Agent(Model):
    __tablename__ = 'agents'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    device_uid = db.Column(db.String(36), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    hostname = db.Column(db.String(150), nullable=True)
    os_version = db.Column(db.String(120), nullable=True)
    agent_version = db.Column(db.String(40), nullable=True)
    signing_secret = db.Column(db.String(128), nullable=False)
    status = db.Column(db.Enum('pending', 'online', 'offline', 'revoked', name='agent_status'), nullable=False, default='pending')
    last_heartbeat_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    store = db.relationship('Store')
    printers = db.relationship('Printer', back_populates='agent', cascade='all, delete-orphan')
