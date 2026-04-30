"""
Aplicación principal Flask para Gestor de Solicitudes
Punto de entrada de la aplicación
"""
import os
import time
import uuid
from flask import Flask, render_template, request, abort, session, send_from_directory, redirect, url_for, jsonify
from KERNEL.config import DevelopmentConfig, config_by_name
from KERNEL.logger import app_logger
from KERNEL.security import get_csrf_token, validate_csrf_token, get_client_fingerprint, get_client_ip
from app.services.weekly_reset_service import run_weekly_reset_if_needed
from app.database import test_connection
from werkzeug.middleware.proxy_fix import ProxyFix

def create_app(config=DevelopmentConfig):
    """
    Factory para crear la aplicación Flask
    
    Args:
        config: Configuración a usar (por defecto DevelopmentConfig)
        
    Returns:
        Aplicación Flask configurada
    """
    # Asegurarse de que Flask pueda encontrar la carpeta de templates
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    templates_dir = os.path.join(base_dir, "templates")
    static_dir = os.path.join(base_dir, "static")

    app = Flask(__name__, template_folder=templates_dir, static_folder=static_dir, static_url_path="/static")
    app.config.from_object(config)

    # Live reload opcional para facilitar cambios de UI en desarrollo.
    if app.config.get("DEV_HOT_RELOAD", False):
        app.config["TEMPLATES_AUTO_RELOAD"] = bool(app.config.get("TEMPLATES_AUTO_RELOAD", True))
        app.jinja_env.auto_reload = bool(app.config.get("TEMPLATES_AUTO_RELOAD", True))
        if app.config.get("STATIC_NO_CACHE", True):
            app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    if hasattr(config, "validate"):
        config.validate()

    if app.config.get("TRUST_PROXY", False):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    
    # Crear carpeta de uploads si no existe
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    
    app_logger.info("Aplicación inicializada")
    
    # Registrar blueprints
    register_blueprints(app)

    # Registrar middleware de seguridad
    register_security_hooks(app)
    
    # Registrar manejadores de errores
    register_error_handlers(app)
    
    # Registrar contexto de template
    register_template_context(app)

    # Registrar endpoints operativos
    register_operational_endpoints(app)
    
    return app


def register_operational_endpoints(app):
    """Endpoints operativos para observabilidad y monitoreo."""

    @app.get("/favicon.ico")
    def favicon():
        return send_from_directory(app.static_folder, "img/logo-emasivo.png", mimetype="image/png")

    @app.get("/healthz")
    def healthz():
        ok = test_connection()
        status = 200 if ok else 503
        return {
            "status": "ok" if ok else "degraded",
            "database": "up" if ok else "down",
            "environment": app.config.get("FLASK_ENV", "development"),
        }, status

def register_blueprints(app):
    """
    Registra todos los blueprints de la aplicación
    
    Args:
        app: Aplicación Flask
    """
    try:
        # Importar blueprints
        from app.routes.solicitud_routes import solicitud_bp
        from app.routes.auth_routes import auth_bp
        from app.routes.admin_routes import admin_bp
        from app.routes.main_routes import main_bp
        
        # Registrar blueprints
        app.register_blueprint(main_bp, url_prefix="/")
        app.register_blueprint(auth_bp, url_prefix="/auth")
        app.register_blueprint(solicitud_bp, url_prefix="/solicitud")
        app.register_blueprint(admin_bp, url_prefix="/admin")
        
        app_logger.info("Blueprints registrados correctamente")
    except ImportError as e:
        app_logger.error(f"Error importando blueprints: {e}")
        raise

def register_error_handlers(app):
    """
    Registra manejadores de errores
    
    Args:
        app: Aplicación Flask
    """
    @app.errorhandler(404)
    def not_found(error):
        return render_template("error_404.html"), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        app_logger.error(f"Error interno: {error}")
        return render_template("error_500.html"), 500
    
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("error_403.html"), 403

    @app.errorhandler(429)
    def too_many_requests(error):
        if (request.path or "").startswith("/admin/api") or (request.path or "").startswith("/solicitud"):
            return jsonify({"status": "error", "message": "Demasiadas solicitudes"}), 429
        return "Demasiadas solicitudes. Intente nuevamente.", 429

def register_template_context(app):
    """
    Registra contexto global para templates
    
    Args:
        app: Aplicación Flask
    """
    @app.context_processor
    def inject_user():
        return {
            "session": session,
            "app_name": "Gestor de Solicitudes",
            "csrf_token": get_csrf_token,
        }


def register_security_hooks(app):
    """Registra validaciones de seguridad transversales."""

    @app.before_request
    def assign_request_id():
        # Permite correlacionar errores entre frontend, API y logs.
        from flask import g
        g.request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())

    @app.before_request
    def weekly_data_reset_guard():
        """Limpieza semanal automatica de datos operativos al iniciar nueva semana."""
        if request.endpoint == "static":
            return None

        now_ts = int(time.time())
        next_check_ts = int(app.config.get("_WEEKLY_RESET_NEXT_CHECK_TS", 0) or 0)
        if now_ts < next_check_ts:
            return None

        # Limita el chequeo para evitar consultas repetidas en cada request.
        app.config["_WEEKLY_RESET_NEXT_CHECK_TS"] = now_ts + 60
        try:
            run_weekly_reset_if_needed(
                options={
                    "enabled": app.config.get("WEEKLY_RESET_ENABLED", True),
                    "retention_weeks": app.config.get("WEEKLY_RESET_RETENTION_WEEKS", 1),
                    "purge_solicitudes": app.config.get("WEEKLY_RESET_PURGE_SOLICITUDES", False),
                    "purge_matrices": app.config.get("WEEKLY_RESET_PURGE_MATRICES", False),
                    "purge_cupos_diarios": app.config.get("WEEKLY_RESET_PURGE_CUPOS_DIARIOS", True),
                    "purge_semana_plan": app.config.get("WEEKLY_RESET_PURGE_SEMANA_PLAN", False),
                }
            )
        except Exception as exc:
            # No bloqueamos la app por mantenimiento; solo registramos el error.
            app_logger.error(f"No se pudo ejecutar limpieza semanal automatica: {exc}")

    @app.before_request
    def enforce_csrf():
        if not app.config.get("CSRF_ENABLED", True):
            return None

        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return None

        # Endpoints no mutables o de sistema.
        exempt_endpoints = {
            "static",
        }
        if (request.endpoint or "") in exempt_endpoints:
            return None

        token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
        if not validate_csrf_token(token):
            app_logger.warning(f"CSRF invalido en endpoint {request.endpoint}")
            return abort(400)

    @app.before_request
    def enforce_session_security():
        if not session:
            return None

        if request.endpoint == "static":
            return None

        session.permanent = True

        now_ts = int(time.time())
        idle_timeout = int(app.config.get("SESSION_IDLE_TIMEOUT_MINUTES", 30) or 30)
        last_seen = int(session.get("_last_seen", now_ts))
        if (now_ts - last_seen) > (idle_timeout * 60):
            app_logger.info("Sesion expirada por inactividad")
            session.clear()
            return redirect(url_for("auth.login_general"))

        if app.config.get("SESSION_FINGERPRINT_ENABLED", True):
            expected_fp = session.get("_client_fp")
            current_fp = get_client_fingerprint()
            if expected_fp and expected_fp != current_fp:
                app_logger.warning("Sesion invalidada por cambio de huella de cliente")
                session.clear()
                return redirect(url_for("auth.login_general"))

        if app.config.get("SESSION_BIND_IP", False):
            expected_ip = session.get("_client_ip")
            current_ip = get_client_ip()
            if expected_ip and expected_ip != current_ip:
                app_logger.warning("Sesion invalidada por cambio de IP")
                session.clear()
                return redirect(url_for("auth.login_general"))

        session["_last_seen"] = now_ts

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        response.headers.setdefault("Cache-Control", "no-store")

        if app.config.get("FORCE_HTTPS", False):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

        csp = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none';"
        )
        response.headers.setdefault("Content-Security-Policy", csp)
        if request.endpoint != "static":
            response.headers.setdefault("X-CSRF-Token", get_csrf_token())
            from flask import g
            response.headers.setdefault("X-Request-Id", getattr(g, "request_id", ""))
        return response

# Crear instancia de la aplicación segun ambiente.
app_env = os.getenv("FLASK_ENV", "development").lower()
app_config = config_by_name.get(app_env, DevelopmentConfig)
app = create_app(app_config)

if __name__ == "__main__":
    app_logger.info("Iniciando servidor de desarrollo...")
    app.run(
        host=app.config.get("APP_HOST", "0.0.0.0"),
        port=app.config.get("APP_PORT", 5000),
        debug=app.config.get("DEBUG", False)
    )