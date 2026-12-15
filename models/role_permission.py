from config.extensions import Model, db, PK_TYPE


class RolePermission(Model):
    __tablename__ = 'role_permissions'

    role_id = db.Column(PK_TYPE, db.ForeignKey('roles.id', ondelete='CASCADE'), primary_key=True)
    permission_id = db.Column(PK_TYPE, db.ForeignKey('permissions.id', ondelete='CASCADE'), primary_key=True)

    role = db.relationship('Role', back_populates='role_permissions')
    permission = db.relationship('Permission')
