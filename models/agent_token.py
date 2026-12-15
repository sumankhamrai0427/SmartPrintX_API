from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class AgentToken(Model):
    __tablename__ = 'agent_tokens'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    agent_id = db.Column(PK_TYPE, db.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    agent = db.relationship('Agent')
