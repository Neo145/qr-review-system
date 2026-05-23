import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Base configuration."""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        f"sqlite:///{os.path.join(BASE_DIR, 'reviews.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    QR_CODE_DIR = os.path.join(BASE_DIR, 'static', 'qr_codes')
    BASE_URL = os.environ.get('BASE_URL') or 'http://localhost:5000'
    WTF_CSRF_ENABLED = True
    # Max content length: 2MB
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    WTF_CSRF_ENABLED = True


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
