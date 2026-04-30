"""Limpieza semanal automatica de datos operativos.

Regla de negocio:
- Las solicitudes y matrices son semanales.
- Al iniciar una nueva semana (lunes 00:00 en adelante), se limpia
  todo lo anterior para comenzar en estado limpio.
"""

from threading import Lock
from datetime import timedelta

from app.database import get_connection
from app.services.solicitud_window_service import get_cycle_start_date
from KERNEL.logger import app_logger

_lock = Lock()
_last_reset_week_start = None


def run_weekly_reset_if_needed(now=None, options=None):
    """Ejecuta mantenimiento semanal una sola vez por proceso y semana.

    Por defecto NO elimina historicos de negocio (solicitudes, matrices, semana_plan).
    Solo purga tablas habilitadas por configuracion y bajo politica de retencion.
    """
    global _last_reset_week_start

    cfg = options or {}
    enabled = bool(cfg.get("enabled", True))
    retention_weeks = int(cfg.get("retention_weeks", 1) or 1)
    purge_solicitudes = bool(cfg.get("purge_solicitudes", False))
    purge_matrices = bool(cfg.get("purge_matrices", False))
    purge_cupos_diarios = bool(cfg.get("purge_cupos_diarios", True))
    purge_semana_plan = bool(cfg.get("purge_semana_plan", False))

    if not enabled:
        return {"executed": False, "reason": "disabled"}

    week_start = get_cycle_start_date(now)
    retention_weeks = max(1, retention_weeks)
    cutoff = week_start - timedelta(days=7 * (retention_weeks - 1))

    with _lock:
        if _last_reset_week_start == week_start:
            return {"executed": False, "week_start": str(week_start)}

        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()

            solicitudes_previas = 0
            matrices_previas = 0
            cupos_diarios_previos = 0
            planes_previos = 0

            if purge_solicitudes:
                cursor.execute("SELECT COUNT(1) FROM solicitudes WHERE fecha < ?", (cutoff,))
                solicitudes_previas = int(cursor.fetchone()[0] or 0)
                cursor.execute("DELETE FROM solicitudes WHERE fecha < ?", (cutoff,))

            if purge_matrices:
                cursor.execute(
                    "SELECT COUNT(1) FROM matriz_cupos_publicacion WHERE semana_inicio < ?",
                    (cutoff,),
                )
                matrices_previas = int(cursor.fetchone()[0] or 0)
                cursor.execute("DELETE FROM matriz_cupos_publicacion WHERE semana_inicio < ?", (cutoff,))

            if purge_cupos_diarios:
                cursor.execute("SELECT COUNT(1) FROM cupos_diarios WHERE fecha < ?", (cutoff,))
                cupos_diarios_previos = int(cursor.fetchone()[0] or 0)
                cursor.execute("DELETE FROM cupos_diarios WHERE fecha < ?", (cutoff,))

            if purge_semana_plan:
                cursor.execute("SELECT COUNT(1) FROM semana_plan WHERE fecha_inicio < ?", (cutoff,))
                planes_previos = int(cursor.fetchone()[0] or 0)
                cursor.execute("DELETE FROM semana_plan WHERE fecha_inicio < ?", (cutoff,))

            conn.commit()

            _last_reset_week_start = week_start
            app_logger.info(
                (
                    "Mantenimiento semanal ejecutado (week_start=%s, cutoff=%s, retention_weeks=%s): "
                    "solicitudes=%s, matrices=%s, cupos_diarios=%s, semana_plan=%s"
                ),
                week_start,
                cutoff,
                retention_weeks,
                solicitudes_previas,
                matrices_previas,
                cupos_diarios_previos,
                planes_previos,
            )

            return {
                "executed": True,
                "week_start": str(week_start),
                "cutoff": str(cutoff),
                "retention_weeks": retention_weeks,
                "purge_solicitudes": purge_solicitudes,
                "purge_matrices": purge_matrices,
                "purge_cupos_diarios": purge_cupos_diarios,
                "purge_semana_plan": purge_semana_plan,
                "solicitudes_deleted": solicitudes_previas,
                "matrices_deleted": matrices_previas,
                "cupos_diarios_deleted": cupos_diarios_previos,
                "semana_plan_deleted": planes_previos,
            }
        except Exception as exc:
            if conn is not None:
                conn.rollback()
            app_logger.error("Error en limpieza semanal automatica: %s", exc)
            raise
        finally:
            if conn is not None:
                conn.close()
