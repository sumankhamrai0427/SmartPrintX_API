from config.extensions import Model, db, PK_TYPE


class Permission(Model):
    __tablename__ = 'permissions'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    code = db.Column(db.String(100), unique=True, nullable=False)
    module = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(255), nullable=True)
