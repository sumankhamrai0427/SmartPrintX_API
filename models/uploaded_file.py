from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class UploadedFile(Model):
    __tablename__ = 'uploaded_files'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_key = db.Column(db.String(500), unique=True, nullable=False)
    mime_type = db.Column(db.String(120), nullable=False)
    file_size_bytes = db.Column(db.BigInteger, nullable=False)
    sha256_hash = db.Column(db.String(64), nullable=False)
    page_count = db.Column(db.Integer, nullable=False)
    converted_pdf_key = db.Column(db.String(500), nullable=True)
    upload_token_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    deleted_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
