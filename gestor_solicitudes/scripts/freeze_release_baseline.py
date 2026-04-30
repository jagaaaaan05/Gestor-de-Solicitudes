"""Congela baseline operativo: snapshot de checks y archivo release marker."""
import json
import os
from datetime import datetime
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_query_single

ROOT = r"c:\dev\gestor_solicitudes"
LOGS = os.path.join(ROOT, "logs")
os.makedirs(LOGS, exist_ok=True)


def mask_value(key, value):
    if value is None:
        return None
    key_u = key.upper()
    if any(token in key_u for token in ["PASSWORD", "SECRET", "KEY", "TOKEN"]):
        return "***MASKED***"
    return value


def collect_db_checks():
    checks = {
        "audit_log_exists": "SELECT CASE WHEN OBJECT_ID('dbo.audit_log', 'U') IS NOT NULL THEN 1 ELSE 0 END",
        "permiso_solicitud_create": """
            SELECT CASE WHEN EXISTS (
                SELECT 1 FROM permiso p
                INNER JOIN modulo m ON m.modulo_id = p.modulo_id
                WHERE m.codigo = 'solicitud' AND p.accion = 'create'
            ) THEN 1 ELSE 0 END
        """,
        "rol_gestor_solicitudes": "SELECT CASE WHEN EXISTS (SELECT 1 FROM rol WHERE codigo = 'GESTOR_SOLICITUDES') THEN 1 ELSE 0 END",
        "rol_admin_operativo": "SELECT CASE WHEN EXISTS (SELECT 1 FROM rol WHERE codigo = 'ADMIN_OPERATIVO') THEN 1 ELSE 0 END",
        "idx_matriz_area_matriz_dia": "SELECT CASE WHEN EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_matriz_area_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_area')) THEN 1 ELSE 0 END",
        "idx_matriz_franja_matriz_dia": "SELECT CASE WHEN EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_matriz_franja_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_franja')) THEN 1 ELSE 0 END",
    }
    out = {}
    for key, sql in checks.items():
        row = execute_query_single(sql)
        out[key] = bool(row and row[0] == 1)
    return out


def build_env_export():
    keys = [
        "FLASK_ENV",
        "FLASK_DEBUG",
        "APP_HOST",
        "APP_PORT",
        "DEV_HOT_RELOAD",
        "TEMPLATES_AUTO_RELOAD",
        "STATIC_NO_CACHE",
        "CSRF_ENABLED",
        "SESSION_COOKIE_HTTPONLY",
        "SESSION_COOKIE_SECURE",
        "SESSION_COOKIE_SAMESITE",
        "TRUST_PROXY",
        "FORCE_HTTPS",
        "LOG_LEVEL",
        "WEEKLY_RESET_ENABLED",
    ]
    return {k: mask_value(k, os.getenv(k)) for k in keys}


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    release_tag = f"v1.0-stable-{ts}"

    payload = {
        "release_tag": release_tag,
        "generated_at": datetime.now().isoformat(),
        "git_repo": False,
        "notes": "Repositorio sin .git detectado; se usa marcador local de release.",
        "env_snapshot": build_env_export(),
        "db_checks": collect_db_checks(),
    }

    baseline_json = os.path.join(LOGS, f"release_baseline_{ts}.json")
    with open(baseline_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    marker = os.path.join(ROOT, "RELEASE_BASELINE.txt")
    with open(marker, "w", encoding="utf-8") as f:
        f.write(f"release_tag={release_tag}\n")
        f.write(f"generated_at={payload['generated_at']}\n")
        f.write(f"baseline_json={baseline_json}\n")

    env_freeze = os.path.join(ROOT, ".env.release.freeze")
    with open(env_freeze, "w", encoding="utf-8") as f:
        f.write("# Export seguro sin secretos para baseline de release\n")
        for k, v in payload["env_snapshot"].items():
            f.write(f"{k}={v if v is not None else ''}\n")

    print(f"Release baseline generado: {release_tag}")
    print(f"Snapshot: {baseline_json}")
    print(f"Marcador: {marker}")
    print(f"Env freeze: {env_freeze}")


if __name__ == "__main__":
    main()
