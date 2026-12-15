from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class UserRole(Model):
    __tablename__ = 'user_roles'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(PK_TYPE, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    role_id = db.Column(PK_TYPE, db.ForeignKey('roles.id', ondelete='CASCADE'), nullable=False)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        db.UniqueConstraint('user_id', 'role_id', 'store_id', name='uq_user_role_store'),
    )

    user = db.relationship('User', back_populates='user_roles')
    role = db.relationship('Role')
    store = db.relationship('Store')
