"""Servicio de matriz de cupos por unidad, area y franja."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from app.database import execute_query, execute_query_single, execute_insert_return_id, execute_update, get_connection

BOGOTA_TZ = ZoneInfo("America/Bogota")

UNIDADES_FIJAS = ["Emasivo 10", "Emasivo 16"]
UNIDADES_CODIGO = {
    "Emasivo 10": "EMA10",
    "Emasivo 16": "EMA16",
}

DIAS_SEMANA = [
    {"id": 1, "nombre": "Lunes"},
    {"id": 2, "nombre": "Martes"},
    {"id": 3, "nombre": "Miercoles"},
    {"id": 4, "nombre": "Jueves"},
    {"id": 5, "nombre": "Viernes"},
    {"id": 6, "nombre": "Sabado"},
    {"id": 7, "nombre": "Domingo"},
]


def inicio_semana(fecha_str=None):
    """Normaliza una fecha al lunes de su semana (lunes-domingo)."""
    if fecha_str:
        dt = datetime.strptime(fecha_str, "%Y-%m-%d")
    else:
        dt = datetime.now(BOGOTA_TZ)

    # Python weekday: lunes=0 ... domingo=6
    monday = dt - timedelta(days=dt.weekday())
    return monday.date() if hasattr(monday, "date") else monday


def _dia_semana_desde_fecha(fecha_str):
    dt = datetime.strptime(fecha_str, "%Y-%m-%d").date()
    return dt.weekday() + 1


def _normalize_cupos_por_dia(item):
    cupos_por_dia = item.get("cupos_por_dia")
    if isinstance(cupos_por_dia, dict):
        normalizado = {}
        for dia in range(1, 8):
            valor = cupos_por_dia.get(str(dia), cupos_por_dia.get(dia, 0))
            normalizado[dia] = max(0, int(valor or 0))
        return normalizado

    base = max(0, int(item.get("cupos_disponibles", 0) or 0))
    return {dia: base for dia in range(1, 8)}


def ensure_unidades_fijas():
    for nombre in UNIDADES_FIJAS:
        row = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE nombre = ?", (nombre,))
        if not row:
            codigo = UNIDADES_CODIGO.get(nombre, nombre.replace(" ", "").upper()[:8])
            codigo_row = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE codigo = ?", (codigo,))
            if codigo_row:
                codigo = f"{codigo}X"
            execute_update(
                "INSERT INTO unidad_funcional (codigo, nombre, activo) VALUES (?, ?, 1)",
                (codigo, nombre),
            )


def _get_unidad_id(unidad_nombre):
    row = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE nombre = ?", (unidad_nombre,))
    if not row:
        raise ValueError(f"Unidad no encontrada: {unidad_nombre}")
    return row[0]


def _get_or_create_borrador_publicacion(unidad_id, semana_inicio, admin_id=None):
    row = execute_query_single(
        """
        SELECT matriz_id FROM matriz_cupos_publicacion
        WHERE unidad_id = ? AND semana_inicio = ? AND estado = 'BORRADOR'
        """,
        (unidad_id, semana_inicio),
    )
    if row:
        return row[0]

    return execute_insert_return_id(
        """
        INSERT INTO matriz_cupos_publicacion (unidad_id, semana_inicio, estado, publicado, created_by_admin_id)
        OUTPUT INSERTED.matriz_id
        VALUES (?, ?, 'BORRADOR', 0, ?)
        """,
        (unidad_id, semana_inicio, admin_id),
    )


def obtener_matriz(unidad_nombre, fecha_semana=None):
    ensure_unidades_fijas()
    semana = inicio_semana(fecha_semana)
    unidad_id = _get_unidad_id(unidad_nombre)

    row_pub = execute_query_single(
        """
        SELECT TOP 1 matriz_id, estado, publicado, publicado_at, created_at
        FROM matriz_cupos_publicacion
        WHERE unidad_id = ? AND semana_inicio = ?
        ORDER BY CASE WHEN estado='PUBLICADA' THEN 0 ELSE 1 END, matriz_id DESC
        """,
        (unidad_id, semana),
    )

    matriz_id = row_pub[0] if row_pub else None
    estado = row_pub[1] if row_pub else "BORRADOR"
    publicado = bool(row_pub[2]) if row_pub else False
    # CHANGE: [Task 2] Expose created_at as Bogotá-local date string for edit-lock check
    created_at_raw = row_pub[4] if row_pub and row_pub[4] else None
    if created_at_raw:
        if hasattr(created_at_raw, 'replace'):
            created_at_bogota = created_at_raw.replace(tzinfo=ZoneInfo("UTC")).astimezone(BOGOTA_TZ)
        else:
            from datetime import datetime as _dt
            created_at_bogota = _dt.fromisoformat(str(created_at_raw)).replace(tzinfo=ZoneInfo("UTC")).astimezone(BOGOTA_TZ)
        cargado_fecha = created_at_bogota.strftime("%Y-%m-%d")
    else:
        cargado_fecha = None

    areas_rows = execute_query("SELECT area_id, nombre FROM area ORDER BY nombre")
    franjas_rows = execute_query("SELECT franja_id, label, hora_inicio, hora_fin FROM franja_horaria ORDER BY hora_inicio")

    area_values = {}
    franja_values = {}
    if matriz_id:
        for row in execute_query(
            "SELECT area_id, dia_semana, cupos_disponibles, cupos_usados FROM matriz_cupos_area WHERE matriz_id = ?",
            (matriz_id,),
        ):
            area_id = row[0]
            dia = int(row[1] or 1)
            area_values.setdefault(area_id, {})[dia] = {
                "cupos_disponibles": row[2],
                "cupos_usados": row[3],
            }

        for row in execute_query(
            "SELECT franja_id, dia_semana, cupos_disponibles, cupos_usados FROM matriz_cupos_franja WHERE matriz_id = ?",
            (matriz_id,),
        ):
            franja_id = row[0]
            dia = int(row[1] or 1)
            franja_values.setdefault(franja_id, {})[dia] = {
                "cupos_disponibles": row[2],
                "cupos_usados": row[3],
            }

    def _celdas_por_dia(values_dict):
        return {str(dia): int(values_dict.get(dia, {}).get("cupos_disponibles", 0) or 0) for dia in range(1, 8)}

    def _valor_referencia(values_dict):
        return int(values_dict.get(1, {}).get("cupos_disponibles", 0) or 0)

    return {
        "unidad": unidad_nombre,
        "semana_inicio": str(semana),
        "estado": estado,
        "publicado": publicado,
        "matriz_id": matriz_id,
        # CHANGE: [Task 2] Date the matrix was first created (Bogotá TZ) for edit-lock
        "cargado_fecha": cargado_fecha,
        "dias": DIAS_SEMANA,
        "areas": [
            {
                "id": a[0],
                "nombre": a[1],
                "cupos_disponibles": _valor_referencia(area_values.get(a[0], {})),
                "cupos_por_dia": _celdas_por_dia(area_values.get(a[0], {})),
            }
            for a in areas_rows
        ],
        "franjas": [
            {
                "id": f[0],
                "label": f[1],
                "hora_inicio": str(f[2])[:5],
                "hora_fin": str(f[3])[:5],
                "cupos_disponibles": _valor_referencia(franja_values.get(f[0], {})),
                "cupos_por_dia": _celdas_por_dia(franja_values.get(f[0], {})),
            }
            for f in franjas_rows
        ],
    }


def guardar_borrador(unidad_nombre, semana_inicio_str, areas, franjas, admin_id=None):
    semana = inicio_semana(semana_inicio_str)
    unidad_id = _get_unidad_id(unidad_nombre)
    matriz_id = _get_or_create_borrador_publicacion(unidad_id, semana, admin_id=admin_id)

    execute_update("DELETE FROM matriz_cupos_area WHERE matriz_id = ?", (matriz_id,))
    execute_update("DELETE FROM matriz_cupos_franja WHERE matriz_id = ?", (matriz_id,))

    for item in areas:
        area_id = int(item.get("id"))
        cupos_por_dia = _normalize_cupos_por_dia(item)
        for dia in range(1, 8):
            execute_update(
                "INSERT INTO matriz_cupos_area (matriz_id, area_id, dia_semana, cupos_disponibles, cupos_usados) VALUES (?, ?, ?, ?, ?)",
                (matriz_id, area_id, dia, int(cupos_por_dia[dia]), 0),
            )

    for item in franjas:
        franja_id = int(item.get("id"))
        cupos_por_dia = _normalize_cupos_por_dia(item)
        for dia in range(1, 8):
            execute_update(
                "INSERT INTO matriz_cupos_franja (matriz_id, franja_id, dia_semana, cupos_disponibles, cupos_usados) VALUES (?, ?, ?, ?, ?)",
                (matriz_id, franja_id, dia, int(cupos_por_dia[dia]), 0),
            )

    return matriz_id


def list_matrices_publicadas():
    """Retorna todas las matrices PUBLICADAS con datos para mostrar en el historial."""
    rows = execute_query(
        """
        SELECT mp.matriz_id, mp.semana_inicio, mp.publicado_at, mp.estado,
               uf.nombre AS unidad
        FROM matriz_cupos_publicacion mp
        INNER JOIN unidad_funcional uf ON uf.unidad_id = mp.unidad_id
        WHERE mp.estado = 'PUBLICADA' AND mp.publicado = 1
        ORDER BY mp.semana_inicio DESC, uf.nombre ASC
        """
    )
    result = []
    for row in rows:
        matriz_id, semana_inicio, publicado_at, estado, unidad = row
        semana_fin = None
        if semana_inicio:
            semana_fin = str(semana_inicio + timedelta(days=6)) if hasattr(semana_inicio, "year") else None
        result.append(
            {
                "id": matriz_id,
                "semana_inicio": str(semana_inicio)[:10] if semana_inicio else None,
                "semana_fin": str(semana_fin)[:10] if semana_fin else None,
                "publicado_at": str(publicado_at)[:16] if publicado_at else None,
                "estado": estado,
                "unidad": unidad,
            }
        )
    return result


def eliminar_matriz(matriz_id):
    """Elimina una matriz y todos sus registros de detalle."""
    execute_update("DELETE FROM matriz_cupos_area WHERE matriz_id = ?", (matriz_id,))
    execute_update("DELETE FROM matriz_cupos_franja WHERE matriz_id = ?", (matriz_id,))
    execute_update("DELETE FROM matriz_cupos_publicacion WHERE matriz_id = ?", (matriz_id,))


def _validar_consistencia_publicacion(matriz_id):
    """Valida que la suma diaria de franjas no supere el total diario de areas."""
    area_rows = execute_query(
        """
        SELECT dia_semana, SUM(cupos_disponibles) AS total_area
        FROM matriz_cupos_area
        WHERE matriz_id = ?
        GROUP BY dia_semana
        """,
        (matriz_id,),
    )
    franja_rows = execute_query(
        """
        SELECT dia_semana, SUM(cupos_disponibles) AS total_franja
        FROM matriz_cupos_franja
        WHERE matriz_id = ?
        GROUP BY dia_semana
        """,
        (matriz_id,),
    )

    area_map = {int(r[0]): int(r[1] or 0) for r in area_rows}
    franja_map = {int(r[0]): int(r[1] or 0) for r in franja_rows}
    dia_nombre = {int(d["id"]): d["nombre"] for d in DIAS_SEMANA}

    inconsistencias = []
    for dia in range(1, 8):
        total_area = area_map.get(dia, 0)
        total_franja = franja_map.get(dia, 0)
        if total_franja > total_area:
            inconsistencias.append(
                f"{dia_nombre.get(dia, f'Dia {dia}')}: franjas={total_franja} supera areas={total_area}"
            )

    if inconsistencias:
        detalle = "; ".join(inconsistencias)
        raise ValueError(
            "No se puede publicar la matriz: los cupos por franja superan el tope diario. " + detalle
        )


def publicar_matriz(unidad_nombre, semana_inicio_str, admin_id=None):
    semana = inicio_semana(semana_inicio_str)
    unidad_id = _get_unidad_id(unidad_nombre)

    borrador_id = _get_or_create_borrador_publicacion(unidad_id, semana, admin_id=admin_id)

    _validar_consistencia_publicacion(borrador_id)

    execute_update(
        """
        UPDATE matriz_cupos_publicacion
        SET estado = 'ARCHIVADA'
        WHERE unidad_id = ? AND semana_inicio = ? AND estado = 'PUBLICADA'
        """,
        (unidad_id, semana),
    )

    execute_update(
        """
        UPDATE matriz_cupos_publicacion
        SET estado = 'PUBLICADA', publicado = 1, publicado_at = GETDATE(), published_by_admin_id = ?
        WHERE matriz_id = ?
        """,
        (admin_id, borrador_id),
    )

    # Cascada: invalidar caché de catálogos para que los usuarios vean
    # las franjas y unidades actualizadas coherentemente con la matriz publicada.
    try:
        from app.services.solicitud_service import invalidate_all_caches
        invalidate_all_caches()
    except Exception:
        pass

    return borrador_id


def _buscar_franja_id_por_label_horario(label, horario):
    hora_i, hora_f = (horario.split("-", 1) + [""])[:2]
    row = execute_query_single(
        """
        SELECT franja_id
        FROM franja_horaria
        WHERE label = ?
          AND LEFT(CONVERT(varchar, hora_inicio, 108), 5) = ?
          AND LEFT(CONVERT(varchar, hora_fin, 108), 5) = ?
        """,
        (label, hora_i.strip(), hora_f.strip()),
    )
    return row[0] if row else None


def obtener_disponibilidad_publicada(unidad, fecha_actividad, area_nombre=None, jornada=None, horario=None):
    try:
        semana = inicio_semana(fecha_actividad)
        dia_semana = _dia_semana_desde_fecha(fecha_actividad)
        unidad_id = _get_unidad_id(unidad)

        row_pub = execute_query_single(
            """
            SELECT matriz_id FROM matriz_cupos_publicacion
            WHERE unidad_id = ? AND semana_inicio = ? AND estado = 'PUBLICADA' AND publicado = 1
            """,
            (unidad_id, semana),
        )
        if not row_pub:
            return {
                "configurado": False,
                "publicado": False,
                "mensaje": "Error: cupos aun no disponibles",
                "cupos_disponibles": 0,
                "fuente": "matriz_no_publicada",
                "semana_inicio": str(semana),
            }

        matriz_id = row_pub[0]

        area_disp = None
        franja_disp = None

        if area_nombre:
            area_row = execute_query_single("SELECT area_id FROM area WHERE nombre = ?", (area_nombre,))
            if area_row:
                row = execute_query_single(
                    "SELECT cupos_disponibles FROM matriz_cupos_area WHERE matriz_id = ? AND area_id = ? AND dia_semana = ?",
                    (matriz_id, area_row[0], dia_semana),
                )
                area_disp = row[0] if row else 0

        if jornada and horario:
            franja_id = _buscar_franja_id_por_label_horario(jornada, horario)
            if franja_id:
                row = execute_query_single(
                    "SELECT cupos_disponibles FROM matriz_cupos_franja WHERE matriz_id = ? AND franja_id = ? AND dia_semana = ?",
                    (matriz_id, franja_id, dia_semana),
                )
                franja_disp = row[0] if row else 0

        # Si no hay filtro por area/franja devolvemos minimo global para referencia.
        if area_disp is None and franja_disp is None:
            a_min = execute_query_single(
                "SELECT MIN(cupos_disponibles) FROM matriz_cupos_area WHERE matriz_id = ? AND dia_semana = ?",
                (matriz_id, dia_semana),
            )
            f_min = execute_query_single(
                "SELECT MIN(cupos_disponibles) FROM matriz_cupos_franja WHERE matriz_id = ? AND dia_semana = ?",
                (matriz_id, dia_semana),
            )
            vals = [v for v in [a_min[0] if a_min else None, f_min[0] if f_min else None] if v is not None]
            cupos = min(vals) if vals else 0
        else:
            vals = [v for v in [area_disp, franja_disp] if v is not None]
            cupos = min(vals) if vals else 0

        return {
            "configurado": True,
            "publicado": True,
            "cupos_disponibles": int(cupos or 0),
            "area_disponibles": area_disp,
            "franja_disponibles": franja_disp,
            "fuente": "matriz_publicada",
            "semana_inicio": str(semana),
        }
    except Exception:
        return {
            "configurado": False,
            "publicado": False,
            "mensaje": "Error: cupos aun no disponibles",
            "cupos_disponibles": 0,
            "fuente": "matriz_no_publicada",
        }


def reservar_cupos_publicados(unidad, fecha_actividad, area_nombre, jornada, horario, cantidad):
    """Reserva cupos en matriz publicada consumiendo area y franja."""
    semana = inicio_semana(fecha_actividad)
    dia_semana = _dia_semana_desde_fecha(fecha_actividad)
    unidad_id = _get_unidad_id(unidad)

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT matriz_id FROM matriz_cupos_publicacion
            WHERE unidad_id = ? AND semana_inicio = ? AND estado = 'PUBLICADA' AND publicado = 1
            """,
            (unidad_id, semana),
        )
        row_pub = cur.fetchone()
        if not row_pub:
            conn.rollback()
            return False, "Error: cupos aun no disponibles"

        matriz_id = row_pub[0]

        cur.execute("SELECT area_id FROM area WHERE nombre = ?", (area_nombre,))
        area_row = cur.fetchone()
        if not area_row:
            conn.rollback()
            return False, f"Area no encontrada: {area_nombre}"
        area_id = area_row[0]

        franja_id = _buscar_franja_id_por_label_horario(jornada, horario)
        if not franja_id:
            conn.rollback()
            return False, f"Franja no encontrada: {jornada}|{horario}"

        cur.execute(
            "SELECT cupos_disponibles, cupos_usados FROM matriz_cupos_area WHERE matriz_id = ? AND area_id = ? AND dia_semana = ?",
            (matriz_id, area_id, dia_semana),
        )
        area_cupos = cur.fetchone()

        cur.execute(
            "SELECT cupos_disponibles, cupos_usados FROM matriz_cupos_franja WHERE matriz_id = ? AND franja_id = ? AND dia_semana = ?",
            (matriz_id, franja_id, dia_semana),
        )
        franja_cupos = cur.fetchone()

        if not area_cupos or not franja_cupos:
            conn.rollback()
            return False, "La matriz publicada no tiene configuracion completa para area o franja"

        area_disp, area_used = area_cupos[0], area_cupos[1]
        franja_disp, franja_used = franja_cupos[0], franja_cupos[1]

        if cantidad > area_disp or cantidad > franja_disp:
            conn.rollback()
            return False, "No hay cupos suficientes en la matriz publicada"

        cur.execute(
            "UPDATE matriz_cupos_area SET cupos_disponibles = ?, cupos_usados = ? WHERE matriz_id = ? AND area_id = ? AND dia_semana = ?",
            (area_disp - cantidad, area_used + cantidad, matriz_id, area_id, dia_semana),
        )
        cur.execute(
            "UPDATE matriz_cupos_franja SET cupos_disponibles = ?, cupos_usados = ? WHERE matriz_id = ? AND franja_id = ? AND dia_semana = ?",
            (franja_disp - cantidad, franja_used + cantidad, matriz_id, franja_id, dia_semana),
        )
        conn.commit()
        return True, None
    except Exception as exc:
        conn.rollback()
        return False, str(exc)
    finally:
        conn.close()
