from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class StoreMember(Model):
    __tablename__ = 'store_members'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(PK_TYPE, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    role_id = db.Column(PK_TYPE, db.ForeignKey('roles.id'), nullable=False)
    custom_permissions_json = db.Column(db.JSON, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (db.UniqueConstraint('store_id', 'user_id', name='uq_store_member'),)

    store = db.relationship('Store')
    user = db.relationship('User')
    role = db.relationship('Role')
