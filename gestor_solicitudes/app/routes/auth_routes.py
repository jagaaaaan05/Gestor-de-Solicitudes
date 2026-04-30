"""Rutas de autenticacion general y de administrador."""
import time
from flask import Blueprint, render_template, request, session, redirect, url_for
from app.services.auth_service import (
    login_admin,
    login_usuario,
    build_admin_auth_payload,
    build_user_auth_payload,
)
from KERNEL.logger import auth_logger
from KERNEL.security import bind_session_security_context, rotate_csrf_token

auth_bp = Blueprint("auth", __name__)

MAX_LOGIN_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 15 * 60
LOCKOUT_SECONDS = 15 * 60
_LOGIN_THROTTLE = {}


def _client_ip():
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def _throttle_keys(identifier):
    ip = _client_ip().lower()
    clean_identifier = (identifier or "").strip().lower()
    return [f"ip:{ip}", f"id:{clean_identifier}|ip:{ip}"]


def _now_ts():
    return int(time.time())


def _cleanup_throttle_state(now_ts):
    stale_before = now_ts - (LOCKOUT_SECONDS * 2)
    to_delete = []
    for key, state in _LOGIN_THROTTLE.items():
        fails = [ts for ts in state.get("fails", []) if ts >= stale_before]
        state["fails"] = fails
        if state.get("locked_until", 0) < stale_before and not fails:
            to_delete.append(key)
    for key in to_delete:
        _LOGIN_THROTTLE.pop(key, None)


def _check_locked(keys):
    now_ts = _now_ts()
    _cleanup_throttle_state(now_ts)

    for key in keys:
        state = _LOGIN_THROTTLE.get(key) or {"fails": [], "locked_until": 0}
        if state.get("locked_until", 0) > now_ts:
            return True, int(state.get("locked_until") - now_ts)

        recent_fails = [ts for ts in state.get("fails", []) if (now_ts - ts) <= LOGIN_WINDOW_SECONDS]
        state["fails"] = recent_fails
        if len(recent_fails) >= MAX_LOGIN_ATTEMPTS:
            state["locked_until"] = now_ts + LOCKOUT_SECONDS
            _LOGIN_THROTTLE[key] = state
            return True, LOCKOUT_SECONDS

        _LOGIN_THROTTLE[key] = state
    return False, 0


def _register_login_failure(keys):
    now_ts = _now_ts()
    for key in keys:
        state = _LOGIN_THROTTLE.get(key) or {"fails": [], "locked_until": 0}
        state["fails"] = [ts for ts in state.get("fails", []) if (now_ts - ts) <= LOGIN_WINDOW_SECONDS]
        state["fails"].append(now_ts)
        if len(state["fails"]) >= MAX_LOGIN_ATTEMPTS:
            state["locked_until"] = now_ts + LOCKOUT_SECONDS
        _LOGIN_THROTTLE[key] = state


def _clear_login_failures(keys):
    for key in keys:
        _LOGIN_THROTTLE.pop(key, None)


def _landing_url_from_permissions(permissions):
    return url_for("main.menu")


def _procesar_login_unificado(identifier, password):
    throttle_keys = _throttle_keys(identifier)

    locked, retry_after = _check_locked(throttle_keys)
    if locked:
        auth_logger.warning(f"Login bloqueado temporalmente para {identifier} desde IP {_client_ip()}")
        return (
            render_template(
                "login_general.html",
                error=f"Demasiados intentos. Intenta de nuevo en {retry_after} segundos.",
            ),
            429,
        )

    # 1) Intentar administrador por username.
    admin = login_admin(identifier, password)
    if admin:
        payload = build_admin_auth_payload(admin)
        session.clear()
        session["auth_user"] = payload["display"]
        session["auth_kind"] = payload["kind"]
        session["admin_id"] = payload["id"]
        session["permissions"] = payload["permissions"]
        session["roles"] = payload["roles"]
        session["admin_username"] = admin.get("usuario")
        rotate_csrf_token()
        bind_session_security_context()
        _clear_login_failures(throttle_keys)
        auth_logger.info(f"Login exitoso admin={admin.get('usuario')} ip={_client_ip()}")
        return redirect(_landing_url_from_permissions(payload.get("permissions")))

    # 2) Intentar usuario por email o identificador.
    user = login_usuario(identifier, password)
    if user:
        payload = build_user_auth_payload(user)
        session.clear()
        session["auth_user"] = payload["display"]
        session["auth_kind"] = payload["kind"]
        session["usuario_id"] = payload["id"]
        session["permissions"] = payload["permissions"]
        session["roles"] = payload["roles"]
        rotate_csrf_token()
        bind_session_security_context()
        _clear_login_failures(throttle_keys)
        auth_logger.info(f"Login exitoso usuario_id={payload.get('id')} ip={_client_ip()}")
        return redirect(_landing_url_from_permissions(payload.get("permissions")))

    _register_login_failure(throttle_keys)
    auth_logger.warning(f"Intento fallido de login general: {identifier} ip={_client_ip()}")
    return render_template("login_general.html", error="Credenciales incorrectas"), 401


@auth_bp.route("/login", methods=["GET", "POST"])
def login_general():
    """Login general para administradores y usuarios."""
    if request.method == "GET":
        if session.get("auth_user") or session.get("admin_id"):
            return redirect(_landing_url_from_permissions(session.get("permissions")))
        return render_template("login_general.html")

    identifier = (request.form.get("identifier") or request.form.get("username") or "").strip()
    password = request.form.get("password", "")

    if not identifier or not password:
        return render_template("login_general.html", error="Usuario/Email y contraseña son obligatorios"), 422

    return _procesar_login_unificado(identifier, password)

@auth_bp.route("/login_admin", methods=["GET", "POST"])
def login_admin_view():
    """Ruta legacy de login admin: redirige al login unificado."""
    if request.method == "GET":
        return redirect(url_for("auth.login_general"), code=302)

    return redirect(url_for("auth.login_general"), code=307)

@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    """
    Logout del administrador
    """
    admin_username = session.get("admin_username", "")
    session.clear()
    rotate_csrf_token()
    auth_logger.info(f"Logout: {admin_username}")
    return redirect(url_for("main.welcome"))
