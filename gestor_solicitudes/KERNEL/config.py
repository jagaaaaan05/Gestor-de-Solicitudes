import os
from datetime import timedelta
from dotenv import load_dotenv

# Carga variables de entorno desde .env, incluso si ya existen en el entorno
load_dotenv(override=True)

class Config:
    """Configuración base de la aplicación"""
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "False") == "True"
    
    # Database Configuration
    DB_SERVER = os.getenv("DB_SERVER")
    DB_DATABASE = os.getenv("DB_DATABASE")
    DB_DRIVER = os.getenv("DB_DRIVER") or os.getenv("DRIVER", "ODBC Driver 17 for SQL Server")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_TRUSTED_CONNECTION = os.getenv("DB_TRUSTED_CONNECTION", "yes")
    
    # Email Configuration
    SMTP_SERVER = os.getenv("SMTP_SERVER")
    SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
    EMAIL_USER = os.getenv("EMAIL_USER")
    EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
    
    # App Configuration
    UPLOAD_FOLDER = "uploads"
    ALLOWED_EXTENSIONS = {"xlsx", "xls"}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT = int(os.getenv("APP_PORT", 5000))

    # Developer experience (optional)
    DEV_HOT_RELOAD = os.getenv("DEV_HOT_RELOAD", "False") == "True"
    TEMPLATES_AUTO_RELOAD = os.getenv("TEMPLATES_AUTO_RELOAD", "False") == "True"
    STATIC_NO_CACHE = os.getenv("STATIC_NO_CACHE", "False") == "True"

    # Session / cookie hardening
    SESSION_COOKIE_HTTPONLY = os.getenv("SESSION_COOKIE_HTTPONLY", "True") == "True"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "False") == "True"
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_REFRESH_EACH_REQUEST = os.getenv("SESSION_REFRESH_EACH_REQUEST", "True") == "True"
    SESSION_TIMEOUT_MINUTES = int(os.getenv("SESSION_TIMEOUT_MINUTES", "120"))
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=SESSION_TIMEOUT_MINUTES)
    SESSION_IDLE_TIMEOUT_MINUTES = int(os.getenv("SESSION_IDLE_TIMEOUT_MINUTES", "30"))
    SESSION_FINGERPRINT_ENABLED = os.getenv("SESSION_FINGERPRINT_ENABLED", "True") == "True"
    SESSION_BIND_IP = os.getenv("SESSION_BIND_IP", "False") == "True"

    # CSRF
    CSRF_ENABLED = os.getenv("CSRF_ENABLED", "True") == "True"
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # Weekly maintenance / data retention
    WEEKLY_RESET_ENABLED = os.getenv("WEEKLY_RESET_ENABLED", "True") == "True"
    WEEKLY_RESET_RETENTION_WEEKS = int(os.getenv("WEEKLY_RESET_RETENTION_WEEKS", "1"))
    WEEKLY_RESET_PURGE_SOLICITUDES = os.getenv("WEEKLY_RESET_PURGE_SOLICITUDES", "False") == "True"
    WEEKLY_RESET_PURGE_MATRICES = os.getenv("WEEKLY_RESET_PURGE_MATRICES", "False") == "True"
    WEEKLY_RESET_PURGE_CUPOS_DIARIOS = os.getenv("WEEKLY_RESET_PURGE_CUPOS_DIARIOS", "True") == "True"
    WEEKLY_RESET_PURGE_SEMANA_PLAN = os.getenv("WEEKLY_RESET_PURGE_SEMANA_PLAN", "False") == "True"
    
    @property
    def DB_CONNECTION_STRING(self):
        """Construir string de conexión a SQL Server"""
        parts = [
            f"DRIVER={{{self.DB_DRIVER}}};",
            f"SERVER={self.DB_SERVER};",
            f"DATABASE={self.DB_DATABASE};",
        ]

        if self.DB_USER and self.DB_PASSWORD:
            parts.append(f"UID={self.DB_USER};")
            parts.append(f"PWD={self.DB_PASSWORD};")
        else:
            parts.append(f"Trusted_Connection={self.DB_TRUSTED_CONNECTION};")

        return "".join(parts)

class DevelopmentConfig(Config):
    """Configuración para desarrollo"""
    DEBUG = True
    # Defaults recomendados en desarrollo local
    DEV_HOT_RELOAD = os.getenv("DEV_HOT_RELOAD", "True") == "True"
    TEMPLATES_AUTO_RELOAD = os.getenv("TEMPLATES_AUTO_RELOAD", "True") == "True"
    STATIC_NO_CACHE = os.getenv("STATIC_NO_CACHE", "True") == "True"

class ProductionConfig(Config):
    """Configuración para producción"""
    DEBUG = False
    FLASK_DEBUG = False

    # Seguridad recomendada en producción
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "True") == "True"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    CSRF_ENABLED = True

    # Infraestructura / proxy
    TRUST_PROXY = os.getenv("TRUST_PROXY", "True") == "True"
    FORCE_HTTPS = os.getenv("FORCE_HTTPS", "True") == "True"

    @classmethod
    def validate(cls):
        if not cls.SECRET_KEY or cls.SECRET_KEY == "dev-secret-key-change-in-production":
            raise RuntimeError("SECRET_KEY insegura para producción. Configure una clave robusta en .env")

class TestingConfig(Config):
    """Configuración para testing"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

# Seleccionar configuración según el ambiente
config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
    "default": DevelopmentConfig,
}