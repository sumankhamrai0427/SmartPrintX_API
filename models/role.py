from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class Role(Model):
    __tablename__ = 'roles'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    is_system = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    role_permissions = db.relationship('RolePermission', back_populates='role', cascade='all, delete-orphan')
