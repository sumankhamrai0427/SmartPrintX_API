# SmartPrintX API (Backend)

**By Smart Computer & Photography** — *Print Smarter. Manage Everything.*

Python 3 + Flask REST API & SocketIO backend for the SmartPrintX QR-Based Smart Printing & Multi-Store SaaS Platform.

## Tech Stack
- **Framework:** Python 3.11+, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-JWT-Extended, Flask-SocketIO, Flask-CORS
- **Validation & Security:** Marshmallow, Argon2id (`argon2-cffi`), HMAC-SHA256 Agent Auth, Private Signed URLs
- **Database:** MySQL 8.0+ (`InnoDB`, `utf8mb4`, `PyMySQL`)
- **Document Pipeline:** PyMuPDF (`fitz`), Pillow, `segno`, optional LibreOffice headless (`DOCX/XLSX/PPTX`)

## Local Setup

1. Create and activate a virtual environment, then install dependencies:
   ```powershell
   python -m venv venv
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Configure `.env` (using `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` or `DATABASE_URL`, plus `SECRET_KEY` and `JWT_SECRET_KEY`).
3. Initialize MySQL 8 using `database/schema.sql` and `database/seed.sql`.
4. Start the server:
   ```powershell
   .\venv\Scripts\python.exe app.py
   ```
   API runs at `http://127.0.0.1:5000` (`/api/v1/health`).

## Running Tests
```powershell
.\venv\Scripts\python.exe -m pytest -v
```
