"""Servicio de auditoria para cambios administrativos."""
import json
from app.database import execute_update
from KERNEL.logger import app_logger


def log_audit_event(
    accion,
    entidad,
    entidad_id=None,
    payload=None,
    actor_usuario_id=None,
    ip=None,
    user_agent=None,
):
    """Registra eventos en audit_log de forma no bloqueante."""
    payload_json = None
    if payload is not None:
        try:
            payload_json = json.dumps(payload, ensure_ascii=True)
        except Exception:
            payload_json = str(payload)

    try:
        execute_update(
            """
            INSERT INTO audit_log (actor_usuario_id, accion, entidad, entidad_id, payload_json, ip, user_agent)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                actor_usuario_id,
                accion,
                entidad,
                str(entidad_id) if entidad_id is not None else None,
                payload_json,
                ip,
                user_agent,
            ),
        )
    except Exception as exc:
        app_logger.warning(f"No se pudo registrar auditoria ({accion}/{entidad}): {exc}")
