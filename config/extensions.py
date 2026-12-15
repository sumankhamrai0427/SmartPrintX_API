from typing import Any, ClassVar
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Typed SQLAlchemy 2.0 declarative base for Flask-SQLAlchemy models."""
    query: ClassVar[Any]


db = SQLAlchemy(model_class=Base)
Model: type[Base] = db.Model  # type: ignore[assignment]
migrate = Migrate()
jwt = JWTManager()
socketio = SocketIO(cors_allowed_origins="*")

# MySQL uses BIGINT UNSIGNED; SQLite requires INTEGER for AUTOINCREMENT primary keys.
PK_TYPE = db.BigInteger().with_variant(db.Integer, 'sqlite')
