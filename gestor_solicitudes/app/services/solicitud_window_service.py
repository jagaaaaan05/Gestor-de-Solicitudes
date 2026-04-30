"""Reglas de ventana semanal para creacion de solicitudes.

Permite configurar desde que dia hasta que dia se puede crear solicitudes.
Excepcion: ADMIN_MASTER siempre puede crear solicitudes.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from threading import Lock

from app.database import get_connection

BOGOTA_TZ = ZoneInfo("America/Bogota")
_table_ready = False
_table_lock = Lock()


def _now_bogota(now=None):
    if now is None:
        return datetime.now(BOGOTA_TZ)
    if now.tzinfo is None:
        return now.replace(tzinfo=BOGOTA_TZ)
    return now.astimezone(BOGOTA_TZ)


def _ensure_table():
    global _table_ready
    if _table_ready:
        return

    with _table_lock:
        if _table_ready:
            return

        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                IF OBJECT_ID('dbo.config_solicitud_ventana', 'U') IS NULL
                BEGIN
                    CREATE TABLE dbo.config_solicitud_ventana (
                        id TINYINT NOT NULL CONSTRAINT PK_config_solicitud_ventana PRIMARY KEY,
                        dia_inicio TINYINT NOT NULL,
                        dia_fin TINYINT NOT NULL,
                        hora_inicio TIME(0) NOT NULL CONSTRAINT DF_cfg_sol_hora_inicio DEFAULT ('00:00:00'),
                        hora_fin TIME(0) NOT NULL CONSTRAINT DF_cfg_sol_hora_fin DEFAULT ('23:59:00'),
                        habilitado BIT NOT NULL CONSTRAINT DF_cfg_sol_habilitado DEFAULT ((1)),
                        fecha_cierre DATE NULL,
                        updated_at DATETIME2(0) NOT NULL CONSTRAINT DF_cfg_sol_updated DEFAULT (SYSUTCDATETIME()),
                        updated_by_admin_id INT NULL,
                        CONSTRAINT CK_cfg_sol_id CHECK (id = 1),
                        CONSTRAINT CK_cfg_sol_dia_inicio CHECK (dia_inicio BETWEEN 1 AND 7),
                        CONSTRAINT CK_cfg_sol_dia_fin CHECK (dia_fin BETWEEN 1 AND 7)
                    );
                END;
                """
            )

            cursor.execute(
                """
                IF NOT EXISTS (SELECT 1 FROM dbo.config_solicitud_ventana WHERE id = 1)
                BEGIN
                    INSERT INTO dbo.config_solicitud_ventana (id, dia_inicio, dia_fin, habilitado, updated_by_admin_id)
                    VALUES (1, 1, 7, 1, NULL);
                END;
                """
            )

            def _has_column(column_name):
                cursor.execute(
                    """
                    SELECT COUNT(1)
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_NAME = 'config_solicitud_ventana' AND COLUMN_NAME = ?
                    """,
                    (column_name,),
                )
                row = cursor.fetchone()
                return bool(row and int(row[0]) > 0)

            if not _has_column("fecha_cierre"):
                cursor.execute("ALTER TABLE dbo.config_solicitud_ventana ADD fecha_cierre DATE NULL;")

            if not _has_column("hora_inicio"):
                cursor.execute("ALTER TABLE dbo.config_solicitud_ventana ADD hora_inicio TIME(0) NULL;")

            if not _has_column("hora_fin"):
                cursor.execute("ALTER TABLE dbo.config_solicitud_ventana ADD hora_fin TIME(0) NULL;")

            cursor.execute("UPDATE dbo.config_solicitud_ventana SET hora_inicio = '00:00:00' WHERE hora_inicio IS NULL;")
            cursor.execute("UPDATE dbo.config_solicitud_ventana SET hora_fin = '23:59:00' WHERE hora_fin IS NULL;")
            conn.commit()
            _table_ready = True
        except Exception:
            if conn is not None:
                conn.rollback()
            raise
        finally:
            if conn is not None:
                conn.close()


def get_window_config():
    _ensure_table()
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, dia_inicio, dia_fin, hora_inicio, hora_fin, habilitado, updated_at, updated_by_admin_id, fecha_cierre
            FROM config_solicitud_ventana
            WHERE id = 1
            """
        )
        row = cursor.fetchone()
        return {
            "id": int(row[0]),
            "dia_inicio": int(row[1]),
            "dia_fin": int(row[2]),
            "hora_inicio": str(row[3])[:5] if row[3] else "00:00",
            "hora_fin": str(row[4])[:5] if row[4] else "23:59",
            "habilitado": bool(row[5]),
            "updated_at": str(row[6]) if row[6] else None,
            "updated_by_admin_id": row[7],
            "fecha_cierre": str(row[8])[:10] if row[8] else None,
        }
    finally:
        if conn is not None:
            conn.close()


def update_window_config(dia_inicio, dia_fin, habilitado, updated_by_admin_id=None, fecha_cierre=None, hora_inicio="00:00", hora_fin="23:59"):
    _ensure_table()
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE config_solicitud_ventana
            SET dia_inicio = ?,
                dia_fin = ?,
                hora_inicio = CAST(? as time),
                hora_fin = CAST(? as time),
                habilitado = ?,
                fecha_cierre = ?,
                updated_at = SYSUTCDATETIME(),
                updated_by_admin_id = ?
            WHERE id = 1
            """,
            (
                int(dia_inicio),
                int(dia_fin),
                str(hora_inicio or "00:00"),
                str(hora_fin or "23:59"),
                1 if bool(habilitado) else 0,
                fecha_cierre,
                updated_by_admin_id,
            ),
        )
        conn.commit()
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if conn is not None:
            conn.close()

    return get_window_config()


def _is_day_in_range(dia_actual, dia_inicio, dia_fin):
    # Rango normal (ej. lunes-viernes)
    if dia_inicio <= dia_fin:
        return dia_inicio <= dia_actual <= dia_fin
    # Rango envolvente (ej. viernes-lunes)
    return dia_actual >= dia_inicio or dia_actual <= dia_fin


def _hhmm_to_minutes(value):
    hh, mm = [int(x) for x in str(value).split(":")[:2]]
    return (hh * 60) + mm


def _is_daytime_in_range(dia_actual, minuto_actual, dia_inicio, minuto_inicio, dia_fin, minuto_fin):
    actual_idx = ((int(dia_actual) - 1) * 1440) + int(minuto_actual)
    inicio_idx = ((int(dia_inicio) - 1) * 1440) + int(minuto_inicio)
    fin_idx = ((int(dia_fin) - 1) * 1440) + int(minuto_fin)

    if inicio_idx <= fin_idx:
        return inicio_idx <= actual_idx <= fin_idx

    # Ventana que cruza de domingo a lunes (o equivalente semanal)
    return actual_idx >= inicio_idx or actual_idx <= fin_idx


def get_cycle_start_date(now=None):
    """Inicio del ciclo operativo segun dia_inicio configurado (00:00 hora Bogota)."""
    cfg = get_window_config()
    dia_inicio = int(cfg.get("dia_inicio", 1) or 1)

    current = _now_bogota(now).date()
    diff = (current.isoweekday() - dia_inicio) % 7
    return current - timedelta(days=diff)


def get_cycle_bounds(now=None):
    """Retorna inicio/fin del ciclo operativo de 7 dias segun dia_inicio configurado."""
    start = get_cycle_start_date(now)
    end = start + timedelta(days=6)
    return start, end


def get_next_cycle_bounds(now=None):
    """Retorna inicio/fin del siguiente ciclo operativo (proxima semana)."""
    start, end = get_cycle_bounds(now)
    return start + timedelta(days=7), end + timedelta(days=7)


def is_submission_allowed(auth_kind=None, admin_username=None, roles=None, now=None):
    # Excepcion: ADMIN_MASTER siempre puede crear solicitudes
    if auth_kind == "admin" and admin_username == "admin_master":
        return True, "ADMIN_MASTER exento"

    roles = roles or []
    for role in roles:
        if isinstance(role, dict) and role.get("codigo") == "ADMIN_MASTER":
            return True, "ADMIN_MASTER exento"

    cfg = get_window_config()
    if not cfg["habilitado"]:
        return False, "La ventana de solicitudes esta deshabilitada temporalmente"

    # Verificar fecha de cierre si esta configurada
    fecha_cierre = cfg.get("fecha_cierre")
    if fecha_cierre:
        from datetime import date as _date
        hoy = _now_bogota(now).date()
        cierre = _date.fromisoformat(fecha_cierre)
        if hoy > cierre:
            return False, (
                f"La ventana de solicitudes cerro el {cierre.strftime('%d/%m/%Y')}. "
                "Contacta al administrador para mas informacion."
            )

    ahora = _now_bogota(now)
    dia_actual = ahora.isoweekday()  # 1=lunes ... 7=domingo
    minuto_actual = ahora.hour * 60 + ahora.minute

    hora_inicio = cfg.get("hora_inicio") or "00:00"
    hora_fin = cfg.get("hora_fin") or "23:59"
    minuto_inicio = _hhmm_to_minutes(hora_inicio)
    minuto_fin = _hhmm_to_minutes(hora_fin)

    permitido = _is_daytime_in_range(
        dia_actual,
        minuto_actual,
        cfg["dia_inicio"],
        minuto_inicio,
        cfg["dia_fin"],
        minuto_fin,
    )
    if permitido:
        return True, "Permitido por configuracion"

    return False, (
        "Fuera de ventana de solicitud: permitido "
        f"desde dia {cfg['dia_inicio']} {hora_inicio} hasta dia {cfg['dia_fin']} {hora_fin} "
        "(1=Lunes ... 7=Domingo, hora Bogota)."
    )
