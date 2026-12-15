from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class AgentPairingToken(Model):
    __tablename__ = 'agent_pairing_tokens'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    code_hash = db.Column(db.String(64), unique=True, nullable=False)
    created_by = db.Column(PK_TYPE, db.ForeignKey('users.id'), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
