import os
from datetime import timedelta
from urllib.parse import quote_plus
from dotenv import load_dotenv

_base_dir = os.path.dirname(__file__)
load_dotenv(os.path.join(_base_dir, '.env'))
load_dotenv(os.path.join(os.path.dirname(_base_dir), '.env'))


class Config:
    """Base Flask configuration for SmartPrintX API."""

    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-smartprintx-secret-key-change-me')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'dev-smartprintx-jwt-secret-change-me')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES_MINUTES', '15'))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv('JWT_REFRESH_TOKEN_EXPIRES_DAYS', '7'))
    )

    _db_user = quote_plus(os.getenv('DB_USER', 'smartprintx_app'))
    _db_pass = quote_plus(os.getenv('DB_PASSWORD', 'change-me-db-password'))
    _db_host = os.getenv('DB_HOST', '127.0.0.1')
    _db_port = os.getenv('DB_PORT', '3306')
    _db_name = os.getenv('DB_NAME', 'smartprintx')

    SQLALCHEMY_DATABASE_URI = os.getenv(
        'DATABASE_URL',
        f'mysql+pymysql://{_db_user}:{_db_pass}@{_db_host}:{_db_port}/{_db_name}?charset=utf8mb4',
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 280,
    }

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv('CORS_ORIGINS', 'http://localhost:5173').split(',')
        if origin.strip()
    ]

    STORAGE_PROVIDER = os.getenv('STORAGE_PROVIDER', 'local')
    LOCAL_STORAGE_PATH = os.getenv(
        'LOCAL_STORAGE_PATH',
        os.path.join(os.path.dirname(__file__), 'storage', 'private'),
    )
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_UPLOAD_SIZE_MB', '50')) * 1024 * 1024

    PORT = int(os.getenv('PORT', '5000'))
    DEBUG = os.getenv('FLASK_ENV', 'development') == 'development'


class TestConfig(Config):
    """Test configuration using isolated in-memory SQLite."""

    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_ENGINE_OPTIONS = {}
