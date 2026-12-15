from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class Store(Model):
    __tablename__ = 'stores'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    owner_user_id = db.Column(PK_TYPE, db.ForeignKey('users.id'), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=True)
    gst_number = db.Column(db.String(30), nullable=True)
    currency = db.Column(db.String(3), nullable=False, default='INR')
    timezone = db.Column(db.String(64), nullable=False, default='Asia/Kolkata')
    status = db.Column(db.Enum('pending', 'active', 'suspended', 'closed', name='store_status'), nullable=False, default='active')
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    owner = db.relationship('User')
    settings = db.relationship('StoreSetting', uselist=False, back_populates='store', cascade='all, delete-orphan')
