import hashlib
import io
import os
import subprocess
import uuid
from datetime import datetime, timedelta, timezone
import fitz  # PyMuPDF
from PIL import Image
from flask import current_app
from werkzeug.utils import secure_filename
from config.extensions import db
from models.store_setting import StoreSetting
from models.uploaded_file import UploadedFile
from utils.security import generate_opaque_token, hash_token

OFFICE_EXTENSIONS = {"docx", "xlsx", "pptx"}
BASE_ALLOWED_EXTENSIONS = {"pdf", "jpg", "jpeg", "png", "txt"}


def is_libreoffice_available() -> bool:
    soffice = os.getenv("SOFFICE_PATH", r"C:\Program Files\LibreOffice\program\soffice.exe")
    return os.path.isfile(soffice)


def get_supported_extensions() -> list[str]:
    exts = sorted(BASE_ALLOWED_EXTENSIONS)
    if is_libreoffice_available():
        exts.extend(sorted(OFFICE_EXTENSIONS))
    return exts


def _validate_magic_bytes(ext: str, data: bytes) -> bool:
    if ext == "pdf":
        return data.startswith(b"%PDF-")
    if ext in {"jpg", "jpeg"}:
        return data.startswith(b"\xff\xd8\xff")
    if ext == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in OFFICE_EXTENSIONS:
        return data.startswith(b"PK\x03\x04")
    if ext == "txt":
        try:
            data.decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return False


def _storage_root() -> str:
    root = current_app.config["LOCAL_STORAGE_PATH"]
    os.makedirs(os.path.join(root, "originals"), exist_ok=True)
    os.makedirs(os.path.join(root, "converted"), exist_ok=True)
    return root


def _render_txt_to_pdf(raw_bytes: bytes, out_pdf_path: str) -> int:
    text = raw_bytes.decode("utf-8", errors="replace")
    doc = fitz.open()
    lines = text.splitlines() or [""]
    lines_per_page = 52
    for i in range(0, len(lines), lines_per_page):
        page = doc.new_page(width=595, height=842)  # A4
        chunk = "\n".join(lines[i : i + lines_per_page])
        page.insert_text((40, 50), chunk, fontsize=10, fontname="cour")
    doc.save(out_pdf_path)
    count = doc.page_count
    doc.close()
    return count


def ingest_uploaded_file(store_id: int, file_storage):
    if not file_storage or not file_storage.filename:
        return None, "No file provided", 400

    safe_name = secure_filename(file_storage.filename)
    if "." not in safe_name:
        return None, "File extension is required", 400
    ext = safe_name.rsplit(".", 1)[1].lower()

    if ext in OFFICE_EXTENSIONS and not is_libreoffice_available():
        return None, "Office document conversion (LibreOffice) is not enabled on this server", 400

    if ext not in BASE_ALLOWED_EXTENSIONS and ext not in OFFICE_EXTENSIONS:
        return None, f"Unsupported file type '.{ext}'", 400

    raw_bytes = file_storage.read()
    if not raw_bytes:
        return None, "Uploaded file is empty", 400

    if not _validate_magic_bytes(ext, raw_bytes):
        return None, "File signature does not match its extension", 400

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    root = _storage_root()
    store_dir = os.path.join(root, "originals", str(store_id))
    os.makedirs(store_dir, exist_ok=True)

    file_uuid = str(uuid.uuid4())
    stored_key = os.path.join("originals", str(store_id), f"{file_uuid}.{ext}")
    abs_original = os.path.join(root, stored_key)

    # Original file is written once and never modified
    with open(abs_original, "wb") as f:
        f.write(raw_bytes)

    converted_pdf_key = None
    page_count = 1

    try:
        if ext == "pdf":
            with fitz.open(abs_original) as doc:
                if doc.page_count < 1:
                    raise ValueError("PDF has 0 pages")
                page_count = doc.page_count
        elif ext in {"jpg", "jpeg", "png"}:
            with Image.open(abs_original) as img:
                img.verify()
            page_count = 1
        elif ext == "txt":
            converted_pdf_key = os.path.join("converted", f"{file_uuid}.pdf")
            page_count = _render_txt_to_pdf(raw_bytes, os.path.join(root, converted_pdf_key))
        elif ext in OFFICE_EXTENSIONS:
            soffice = os.getenv("SOFFICE_PATH", r"C:\Program Files\LibreOffice\program\soffice.exe")
            conv_dir = os.path.join(root, "converted")
            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", conv_dir, abs_original],
                check=True,
                timeout=30,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            expected_pdf = os.path.join(conv_dir, f"{file_uuid}.pdf")
            with fitz.open(expected_pdf) as doc:
                page_count = doc.page_count
            converted_pdf_key = os.path.join("converted", f"{file_uuid}.pdf")
    except Exception as exc:
        if os.path.exists(abs_original):
            os.remove(abs_original)
        return None, f"Invalid or unreadable document: {exc}", 400

    setting = StoreSetting.query.filter_by(store_id=store_id).first()
    retention_hours = setting.retention_hours if setting else 24
    raw_upload_token = generate_opaque_token(24)

    record = UploadedFile(
        store_id=store_id,
        original_filename=safe_name,
        stored_key=stored_key.replace("\\", "/"),
        mime_type=file_storage.mimetype or "application/octet-stream",
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256_hash,
        page_count=page_count,
        converted_pdf_key=converted_pdf_key.replace("\\", "/") if converted_pdf_key else None,
        upload_token_hash=hash_token(raw_upload_token),
        expires_at=datetime.now(timezone.utc) + timedelta(hours=retention_hours),
    )
    db.session.add(record)
    db.session.commit()

    return {
        "file_id": record.id,
        "original_filename": record.original_filename,
        "file_size_bytes": record.file_size_bytes,
        "page_count": record.page_count,
        "upload_token": raw_upload_token,
    }, None, 201


def render_preview_png(store_id: int, file_id: int, upload_token: str, page: int = 1):
    record = UploadedFile.query.filter_by(id=file_id, store_id=store_id, deleted_at=None).first()
    if not record or record.upload_token_hash != hash_token(upload_token or ""):
        return None, "File not found or unauthorized", 404

    if page < 1 or page > record.page_count:
        return None, "Page out of range", 400

    root = _storage_root()
    target_rel = record.converted_pdf_key or record.stored_key
    abs_path = os.path.join(root, target_rel)
    if not os.path.isfile(abs_path):
        return None, "File content missing", 404

    ext = target_rel.rsplit(".", 1)[-1].lower()
    if ext == "pdf":
        with fitz.open(abs_path) as doc:
            pix = doc[page - 1].get_pixmap(matrix=fitz.Matrix(1.2, 1.2))
            return io.BytesIO(pix.tobytes("png")), None, 200

    with Image.open(abs_path) as img:
        img.thumbnail((900, 900))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return buf, None, 200
