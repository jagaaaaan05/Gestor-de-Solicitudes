"""
Modulo de seguridad de la aplicacion
"""
from werkzeug.security import generate_password_hash, check_password_hash
from flask import session, redirect, url_for, abort, request, jsonify
from functools import wraps
import secrets
import hmac
import hashlib
import time
import threading
import re
from datetime import date as _date
from datetime import time as _time

_RATE_LIMIT_STATE = {}
_RATE_LIMIT_LOCK = threading.Lock()


def hash_password(password):
    """Genera hash de contrasena seguro."""
    return generate_password_hash(password, method="pbkdf2:sha256")


def verify_password(password, password_hash):
    """Verifica contrasena contra su hash."""
    return check_password_hash(password_hash, password)


def generate_secure_token(length=32):
    """Genera token seguro."""
    return secrets.token_hex(length // 2)


def get_csrf_token():
    """Obtiene o crea token CSRF de la sesion actual."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def rotate_csrf_token():
    """Rota token CSRF y conserva temporalmente el anterior para transicion segura."""
    old = session.get("_csrf_token")
    token = secrets.token_urlsafe(32)
    session["_csrf_token"] = token
    if old:
        session["_csrf_token_prev"] = old
        session["_csrf_token_prev_ts"] = int(time.time())
    return token


def validate_csrf_token(token):
    """Valida token CSRF recibido contra token de sesion."""
    if not token:
        return False

    session_token = session.get("_csrf_token")
    if session_token and hmac.compare_digest(str(token), str(session_token)):
        return True

    prev = session.get("_csrf_token_prev")
    prev_ts = int(session.get("_csrf_token_prev_ts", 0) or 0)
    if prev and (int(time.time()) - prev_ts) <= 120:
        return hmac.compare_digest(str(token), str(prev))

    return False


def rate_limit(max_requests, window_seconds, methods=None):
    """Decorador de limitacion de tasa en memoria por endpoint + cliente."""
    methods_set = {m.upper() for m in (methods or [])}

    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if methods_set and request.method.upper() not in methods_set:
                return f(*args, **kwargs)

            client_ip = get_client_ip()
            endpoint = request.endpoint or request.path
            key = f"{client_ip}|{endpoint}|{request.method.upper()}"
            now = int(time.time())

            with _RATE_LIMIT_LOCK:
                bucket = _RATE_LIMIT_STATE.get(key, [])
                bucket = [ts for ts in bucket if (now - ts) < int(window_seconds)]

                if len(bucket) >= int(max_requests):
                    retry_after = max(1, int(window_seconds) - (now - bucket[0]))
                    resp = jsonify(
                        {
                            "status": "error",
                            "message": "Demasiadas solicitudes. Intenta nuevamente en unos segundos.",
                            "retry_after": retry_after,
                        }
                    )
                    resp.headers["Retry-After"] = str(retry_after)
                    return resp, 429

                bucket.append(now)
                _RATE_LIMIT_STATE[key] = bucket

            return f(*args, **kwargs)

        return wrapped

    return decorator


def validate_json_payload(data, schema, allow_unknown=False):
    """Valida y normaliza payload JSON segun esquema simple por campo."""
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise ValueError("El cuerpo JSON debe ser un objeto")

    if not allow_unknown:
        unknown = [k for k in data.keys() if k not in schema]
        if unknown:
            raise ValueError(f"Campos no permitidos: {', '.join(sorted(unknown))}")

    normalized = {}
    for field, rules in schema.items():
        rules = rules or {}
        required = bool(rules.get("required", False))
        expected_type = rules.get("type", "str")
        raw = data.get(field, None)

        if raw is None:
            if required:
                raise ValueError(f"{field} es obligatorio")
            if "default" in rules:
                normalized[field] = rules.get("default")
            continue

        if expected_type == "str":
            value = str(raw).strip()
            if required and not value:
                raise ValueError(f"{field} es obligatorio")
            min_length = rules.get("min_length")
            max_length = rules.get("max_length")
            if min_length is not None and len(value) < int(min_length):
                raise ValueError(f"{field} debe tener al menos {min_length} caracteres")
            if max_length is not None and len(value) > int(max_length):
                raise ValueError(f"{field} excede longitud maxima de {max_length}")
            pattern = rules.get("pattern")
            if pattern and value and not re.fullmatch(pattern, value):
                raise ValueError(f"{field} tiene formato invalido")
            choices = rules.get("choices")
            if choices is not None and value not in set(choices):
                raise ValueError(f"{field} tiene un valor no permitido")
            normalized[field] = value

        elif expected_type == "int":
            try:
                value = int(raw)
            except Exception as exc:
                raise ValueError(f"{field} debe ser numerico") from exc
            min_v = rules.get("min")
            max_v = rules.get("max")
            if min_v is not None and value < int(min_v):
                raise ValueError(f"{field} debe ser >= {min_v}")
            if max_v is not None and value > int(max_v):
                raise ValueError(f"{field} debe ser <= {max_v}")
            normalized[field] = value

        elif expected_type == "bool":
            normalized[field] = bool(raw)

        elif expected_type == "list":
            if not isinstance(raw, list):
                raise ValueError(f"{field} debe ser una lista")
            item_type = rules.get("item_type")
            if item_type == "int":
                try:
                    value = [int(x) for x in raw]
                except Exception as exc:
                    raise ValueError(f"{field} debe contener enteros") from exc
            elif item_type == "str":
                value = [str(x).strip() for x in raw]
            else:
                value = raw
            min_items = rules.get("min_items")
            if min_items is not None and len(value) < int(min_items):
                raise ValueError(f"{field} debe tener al menos {min_items} elementos")
            normalized[field] = value

        elif expected_type == "date":
            value = str(raw).strip()
            if value:
                try:
                    _date.fromisoformat(value)
                except Exception as exc:
                    raise ValueError(f"{field} debe tener formato AAAA-MM-DD") from exc
            normalized[field] = value or None

        elif expected_type == "time":
            value = str(raw).strip()
            try:
                _time.fromisoformat(value)
            except Exception as exc:
                raise ValueError(f"{field} debe tener formato HH:MM") from exc
            normalized[field] = value

        else:
            raise ValueError(f"Tipo no soportado para {field}: {expected_type}")

    return normalized


def require_login(f):
    """Decorador para requerir login de usuario."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "usuario_id" not in session:
            return redirect(url_for("main.welcome"))
        return f(*args, **kwargs)

    return decorated_function


def require_admin(f):
    """Decorador para requerir login de administrador."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "admin_id" not in session:
            return redirect(url_for("admin.login"))
        return f(*args, **kwargs)

    return decorated_function


def has_permission(permission_code):
    """Verifica si la sesion actual tiene un permiso especifico."""
    # Compatibilidad legacy: solo admins sin roles ni permisos tienen acceso total.
    if "admin_id" in session and not session.get("permissions") and not (session.get("roles") or []):
        return True

    permissions = session.get("permissions") or []
    if "*" in permissions:
        return True

    legacy_aliases = {
        "admin.panel.view": ["admin.view"],
        "config.view": ["admin.view"],
        "config.create": ["admin.create"],
        "config.edit": ["admin.edit"],
        "config.delete": ["admin.delete"],
        "matriz.view": ["admin.view"],
        "matriz.edit": ["admin.edit", "admin.create"],
        "matriz.publish": ["admin.edit", "admin.create"],
        "estadistica.view": ["admin.view"],
    }

    if permission_code in permissions:
        return True

    for alias in legacy_aliases.get(permission_code, []):
        if alias in permissions:
            return True

    return False


def require_permission(permission_code):
    """Decorador para exigir permiso RBAC especifico."""

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "auth_user" not in session and "admin_id" not in session:
                return redirect(url_for("auth.login_general"))
            if not has_permission(permission_code):
                return abort(403)
            return f(*args, **kwargs)

        return decorated_function

    return decorator


def require_any_permission(permission_codes):
    """Decorador para permitir acceso cuando tenga alguno de los permisos."""

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "auth_user" not in session and "admin_id" not in session:
                return redirect(url_for("auth.login_general"))

            for permission_code in permission_codes:
                if has_permission(permission_code):
                    return f(*args, **kwargs)

            return abort(403)

        return decorated_function

    return decorator


def validate_session():
    """Valida que exista una sesion activa."""
    return "usuario_id" in session or "admin_id" in session


def get_client_ip():
    """Obtiene IP cliente considerando proxy reverso."""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def get_client_fingerprint():
    """Genera huella simple del cliente basada en headers estables."""
    user_agent = request.headers.get("User-Agent", "")
    accept_language = request.headers.get("Accept-Language", "")
    raw = f"{user_agent}|{accept_language}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def bind_session_security_context():
    """Asocia metadatos de seguridad a la sesion autenticada."""
    now_ts = int(time.time())
    session["_last_seen"] = now_ts
    session["_created_at"] = now_ts
    session["_client_fp"] = get_client_fingerprint()
    session["_client_ip"] = get_client_ip()