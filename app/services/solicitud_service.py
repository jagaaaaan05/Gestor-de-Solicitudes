"""
Servicio de gestión de solicitudes
Lógica de negocio para crear y actualizar solicitudes
"""
import time
from copy import deepcopy
from contextlib import contextmanager
from app.database import execute_query, execute_query_single, execute_update, atomic_transaction
from app.models.usuario_model import Solicitud, UsuarioSolicitud, Cupo, CupoDiario
from app.services.matriz_cupos_service import obtener_disponibilidad_publicada, reservar_cupos_publicados
from app.services.estado_service import validar_estado_inicial, ESTADO_BORRADOR, ESTADO_PENDIENTE
from KERNEL.logger import db_logger, app_logger


CATALOG_CACHE_TTL_SECONDS = 60
_catalog_cache = {
    "data": None,
    "ts": 0.0,
}

# Registro de callbacks de invalidación adicionales (patrón cascada)
_cache_invalidation_registry: list = []


def register_cache_invalidator(fn):
    """
    Registra una función adicional de invalidación de caché.
    Cuando se llame a invalidate_all_caches(), se invocarán todos los callbacks registrados.
    """
    if fn not in _cache_invalidation_registry:
        _cache_invalidation_registry.append(fn)


def invalidate_catalogos_cache():
    """Invalida cache en memoria de catalogos de solicitud."""
    _catalog_cache["data"] = None
    _catalog_cache["ts"] = 0.0


def invalidate_all_caches():
    """
    Invalida la caché de catálogos y todos los caches adicionales registrados (cascada).
    Usar cuando se modifique cualquier dato maestro: unidades, áreas, franjas, matrices.
    """
    invalidate_catalogos_cache()
    for fn in list(_cache_invalidation_registry):
        try:
            fn()
        except Exception as _e:
            app_logger.warning(f"Cache invalidation callback error: {_e}")


def obtener_catalogos_solicitud():
    """Obtiene catálogos necesarios para la vista pública de solicitudes."""
    now = time.time()
    cached = _catalog_cache.get("data")
    if cached and (now - _catalog_cache.get("ts", 0.0)) < CATALOG_CACHE_TTL_SECONDS:
        return deepcopy(cached)

    data = {
        "unidades": [
            {"id": row[0], "nombre": row[1]}
            for row in execute_query(
                "SELECT unidad_id, nombre FROM unidad_funcional WHERE activo = 1 ORDER BY nombre"
            )
        ],
        "areas": [
            {"id": row[0], "nombre": row[1]}
            for row in execute_query("SELECT area_id, nombre FROM area ORDER BY nombre")
        ],
        "actividades": [
            {"id": row[0], "nombre": row[1]}
            for row in execute_query("SELECT actividad_id, nombre FROM actividad ORDER BY nombre")
        ],
        "lugares": [
            {"id": row[0], "nombre": row[1]}
            for row in execute_query("SELECT lugar_id, nombre FROM lugar ORDER BY nombre")
        ],
        "franjas": [
            {
                "id": row[0],
                "label": row[1],
                "hora_inicio": str(row[2])[:5],
                "hora_fin": str(row[3])[:5],
                "horario": f"{str(row[2])[:5]}-{str(row[3])[:5]}"
            }
            for row in execute_query(
                "SELECT franja_id, label, hora_inicio, hora_fin FROM franja_horaria ORDER BY hora_inicio"
            )
        ]
    }

    _catalog_cache["data"] = data
    _catalog_cache["ts"] = now
    return deepcopy(data)


def validar_campos_lookup(solicitud_data):
    """
    Pre-valida los campos de lookup de una solicitud contra las tablas de referencia.
    Debe llamarse ANTES de la transacción ACID para fallar rápido con mensajes claros.

    Returns:
        Tupla (valido: bool, errores: list[str])
    """
    errores = []
    unidad    = (solicitud_data.get("unidad")    or "").strip()
    area      = (solicitud_data.get("area")      or "").strip()
    actividad = (solicitud_data.get("actividad") or "").strip()
    lugar     = (solicitud_data.get("lugar")     or "").strip()
    jornada   = (solicitud_data.get("jornada")   or "").strip()
    horario   = (solicitud_data.get("horario")   or "").strip()

    if not execute_query_single(
        "SELECT 1 FROM unidad_funcional WHERE nombre = ? AND activo = 1", (unidad,)
    ):
        errores.append(f"Unidad '{unidad}' no existe o está inactiva")

    if area and not execute_query_single("SELECT 1 FROM area WHERE nombre = ?", (area,)):
        errores.append(f"Área '{area}' no existe en el catálogo")

    if actividad and not execute_query_single("SELECT 1 FROM actividad WHERE nombre = ?", (actividad,)):
        errores.append(f"Actividad '{actividad}' no existe en el catálogo")

    if lugar and not execute_query_single("SELECT 1 FROM lugar WHERE nombre = ?", (lugar,)):
        errores.append(f"Lugar '{lugar}' no existe en el catálogo")

    if jornada and horario:
        hora_i, hora_f = (horario.split("-", 1) + [""])[:2]
        if not execute_query_single(
            """SELECT 1 FROM franja_horaria
               WHERE label = ?
                 AND LEFT(CONVERT(varchar, hora_inicio, 108), 5) = ?
                 AND LEFT(CONVERT(varchar, hora_fin,    108), 5) = ?""",
            (jornada, hora_i.strip(), hora_f.strip()),
        ):
            errores.append(f"Franja horaria '{jornada}|{horario}' no existe en el catálogo")

    return (len(errores) == 0), errores


def obtener_disponibilidad_cupos(unidad, fecha_actividad, area=None, jornada=None, horario=None):
    """Obtiene disponibilidad de cupos via matriz publicada de la semana actual."""
    if not unidad or not fecha_actividad:
        return {
            "unidad": unidad,
            "fecha": fecha_actividad,
            "fuente": "matriz_no_publicada",
            "cupos_disponibles": 0,
            "configurado": False,
            "publicado": False,
            "mensaje": "Error: cupos aun no disponibles",
        }

    data = obtener_disponibilidad_publicada(
        unidad,
        fecha_actividad,
        area_nombre=area,
        jornada=jornada,
        horario=horario,
    )
    data["unidad"] = unidad
    data["fecha"] = fecha_actividad
    return data


def reservar_cupos_para_solicitud(unidad, fecha_actividad, cantidad_operadores):
    """Wrapper legacy para reservar cupos (sin area/franja) en matriz publicada."""
    disponibilidad = obtener_disponibilidad_cupos(unidad, fecha_actividad)
    return False, disponibilidad

def guardar_solicitud(data):
    """
    Guarda una nueva solicitud en la base de datos
    
    Args:
        data: Dictionary con datos de la solicitud
        
    Returns:
        ID de la solicitud creada
    """
    try:
        solicitud_id = Solicitud.create(
            unidad=data.get("unidad"),
            fecha_actividad=data.get("fecha_actividad"),
            usuario_creador=data.get("usuario_creador", "Anónimo"),
            cantidad_usuarios=data.get("cantidad_usuarios", 0),
            area=data.get("area", ""),
            actividad=data.get("actividad", ""),
            lugar=data.get("lugar", ""),
            jornada=data.get("jornada", ""),
            horario=data.get("horario", ""),
            tipo_solicitud=data.get("tipo_solicitud", "GENERAL"),
        )
        
        app_logger.info(f"Solicitud {solicitud_id} creada exitosamente")
        return solicitud_id
    
    except Exception as e:
        db_logger.error(f"Error guardando solicitud: {e}")
        raise

def guardar_operadores(operadores, solicitud_id):
    """
    Guarda operadores asociados a una solicitud
    
    Args:
        operadores: Lista de diccionarios con datos de operadores
        solicitud_id: ID de la solicitud
        
    Returns:
        Cantidad de operadores guardados
    """
    try:
        operadores_guardados = 0
        
        for operador in operadores:
            try:
                UsuarioSolicitud.create(
                    solicitud_id=solicitud_id,
                    nombre=operador.get("nombre"),
                    documento=operador.get("documento"),
                    correo=operador.get("correo"),
                    cedula=operador.get("cedula"),
                    unidad=operador.get("unidad"),
                    codigo_operador=operador.get("codigo_operador"),
                )
                operadores_guardados += 1
            except Exception as e:
                db_logger.warning(f"Error guardando operador {operador.get('nombre')}: {e}")
        
        # Actualizar cantidad de usuarios en solicitud.
        execute_update(
            """
            UPDATE solicitudes
            SET cupos_solicitados = ?
            WHERE solicitud_id = ?
            """,
            (operadores_guardados, solicitud_id),
        )
        
        app_logger.info(f"{operadores_guardados} operadores guardados para solicitud {solicitud_id}")
        return operadores_guardados
    
    except Exception as e:
        db_logger.error(f"Error guardando operadores: {e}")
        raise

def obtener_solicitud_con_usuarios(solicitud_id):
    """
    Obtiene una solicitud con sus usuarios asociados
    
    Args:
        solicitud_id: ID de la solicitud
        
    Returns:
        Dictionary con datos completos de la solicitud
    """
    try:
        solicitud = Solicitud.get_by_id(solicitud_id)
        
        if solicitud:
            usuarios = UsuarioSolicitud.get_by_solicitud_id(solicitud_id)
            solicitud["usuarios"] = usuarios
        
        return solicitud
    
    except Exception as e:
        db_logger.error(f"Error obteniendo solicitud: {e}")
        raise

def obtener_estadisticas_unidad(unidad):
    """
    Obtiene estadísticas de solicitudes por unidad
    
    Args:
        unidad: Nombre de la unidad
        
    Returns:
        Dictionary con estadísticas
    """
    try:
        solicitudes = Solicitud.get_by_unidad(unidad)
        
        total_solicitudes = len(solicitudes)
        total_usuarios = sum(s.get("cantidad_usuarios", 0) for s in solicitudes)
        cupos = Cupo.get_by_unidad(unidad)
        
        return {
            "unidad": unidad,
            "total_solicitudes": total_solicitudes,
            "total_usuarios": total_usuarios,
            "cupos_disponibles": cupos.get("cupos_disponibles", 0) if cupos else 0,
            "cupos_usados": cupos.get("cupos_usados", 0) if cupos else 0,
            "solicitudes": solicitudes
        }
    
    except Exception as e:
        db_logger.error(f"Error obteniendo estadísticas: {e}")
        raise

def procesar_solicitud_completa(solicitud_data, operadores_list):
    """
    Procesa una solicitud completa de forma ATÓMICA: crea solicitud, guarda usuarios y reserva cupos.
    
    TRANSACCIÓN ACID:
    1. Verificar disponibilidad de cupos (fuera de transacción)
    2. Dentro de transacción:
       - Crear solicitud en estado BORRADOR
       - Guardar operadores asociados
       - Actualizar cupos_solicitados
       - Cambiar estado a PENDIENTE
    3. Si todo sale bien → COMMIT automático
    4. Si algo falla → ROLLBACK automático
    
    Args:
        solicitud_data: Dictionary con datos de la solicitud
        operadores_list: Lista de operadores a guardar
        
    Returns:
        Dictionary con resultado del proceso
    """
    try:
        unidad = solicitud_data.get("unidad")
        fecha_actividad = solicitud_data.get("fecha_actividad")
        cantidad_solicitada = solicitud_data.get("cantidad_usuarios", 0)
        try:
            cantidad_solicitada = int(cantidad_solicitada)
        except (TypeError, ValueError):
            cantidad_solicitada = 0

        if cantidad_solicitada <= 0:
            cantidad_solicitada = len(operadores_list)

        if cantidad_solicitada <= 0:
            return {"exitoso": False, "error": "La cantidad solicitada debe ser mayor a cero."}

        # ====================================================================
        # PASO 0: Validar integridad referencial (tablas lookup)
        # ====================================================================
        lookup_valido, lookup_errores = validar_campos_lookup(solicitud_data)
        if not lookup_valido:
            msg = "; ".join(lookup_errores)
            app_logger.warning(f"Validación de lookup fallida: {msg}")
            return {"exitoso": False, "error": f"Datos de catálogo inválidos: {msg}"}

        # ====================================================================
        # PASO 1: Verificar disponibilidad (SIN transacción, solo lectura)
        # ====================================================================
        disponibilidad = obtener_disponibilidad_publicada(
            unidad,
            fecha_actividad,
            area_nombre=solicitud_data.get("area"),
            jornada=solicitud_data.get("jornada"),
            horario=solicitud_data.get("horario"),
        )

        if not disponibilidad.get("publicado"):
            return {"exitoso": False, "error": "Error: cupos aun no disponibles"}

        if cantidad_solicitada > 0:
            reservado, reserva_error = reservar_cupos_publicados(
                unidad,
                fecha_actividad,
                solicitud_data.get("area"),
                solicitud_data.get("jornada"),
                solicitud_data.get("horario"),
                cantidad_solicitada,
            )
            if not reservado:
                error_msg = (
                    reserva_error
                    or f"No hay cupos suficientes en la unidad {unidad} para {cantidad_solicitada} usuarios."
                )
                app_logger.warning(error_msg)
                return {"exitoso": False, "error": error_msg}

        # ====================================================================
        # PASO 2: Crear solicitud y guardar operadores (CON transacción ACID)
        # ====================================================================
        solicitud_id = None
        cantidad_operadores_guardados = 0
        
        with atomic_transaction() as txn:
            # Crear solicitud en estado BORRADOR
            solicitud_id = _crear_solicitud_en_transaccion(txn, solicitud_data)
            
            # Guardar operadores
            if operadores_list:
                cantidad_operadores_guardados = _guardar_operadores_en_transaccion(
                    txn, operadores_list, solicitud_id
                )
            else:
                cantidad_operadores_guardados = cantidad_solicitada
            
            # Actualizar cantidad de usuarios en solicitud
            txn.execute(
                "UPDATE solicitudes SET cupos_solicitados = ? WHERE solicitud_id = ?",
                (cantidad_operadores_guardados, solicitud_id)
            )
            
            # Cambiar estado de BORRADOR a PENDIENTE
            txn.execute(
                "UPDATE solicitudes SET estado = ? WHERE solicitud_id = ?",
                (ESTADO_PENDIENTE, solicitud_id)
            )
            
            db_logger.info(f"Transaccion SQL: Solicitud {solicitud_id} creada: BORRADOR -> PENDIENTE")

        # ====================================================================
        # PASO 3: Obtener solicitud actualizada y retornar resultado
        # ====================================================================
        solicitud = obtener_solicitud_con_usuarios(solicitud_id)

        resultado = {
            "exitoso": True,
            "solicitud_id": solicitud_id,
            "cantidad_usuarios": cantidad_operadores_guardados,
            "solicitud": solicitud,
            "disponibilidad": disponibilidad,
        }

        app_logger.info(f"Solicitud {solicitud_id} procesada completamente (ACID)")
        return resultado
    
    except Exception as e:
        app_logger.error(f"Error procesando solicitud completa (rollback automatico): {e}")
        return {
            "exitoso": False,
            "error": str(e)
        }


def _crear_solicitud_en_transaccion(txn, solicitud_data):
    """
    Crea una solicitud dentro de una transacción (llamada internamente).
    Retorna el ID de la solicitud creada.
    """
    from app.database import execute_query_single
    
    unidad = solicitud_data.get("unidad")
    fecha_actividad = solicitud_data.get("fecha_actividad")
    usuario_creador = solicitud_data.get("usuario_creador", "Anónimo")
    cantidad_usuarios = solicitud_data.get("cantidad_usuarios", 0)
    area = solicitud_data.get("area", "")
    actividad = solicitud_data.get("actividad", "")
    lugar = solicitud_data.get("lugar", "")
    jornada = solicitud_data.get("jornada", "")
    horario = solicitud_data.get("horario", "")
    tipo_solicitud = solicitud_data.get("tipo_solicitud", "GENERAL")

    # Obtener IDs de las referencias (fuera de transacción, solo lectura)
    _unidad_row = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE nombre = ?", (unidad,))
    if not _unidad_row:
        raise ValueError(f"Unidad no encontrada: '{unidad}'")
    unidad_id = _unidad_row[0]

    _area_row = execute_query_single("SELECT area_id FROM area WHERE nombre = ?", (area,))
    if not _area_row:
        raise ValueError(f"Área no encontrada: '{area}'")
    area_id = _area_row[0]

    _act_row = execute_query_single("SELECT actividad_id FROM actividad WHERE nombre = ?", (actividad,))
    if not _act_row:
        raise ValueError(f"Actividad no encontrada: '{actividad}'")
    actividad_id = _act_row[0]

    _lugar_row = execute_query_single("SELECT lugar_id FROM lugar WHERE nombre = ?", (lugar,))
    if not _lugar_row:
        raise ValueError(f"Lugar no encontrado: '{lugar}'")
    lugar_id = _lugar_row[0]

    hora_i, hora_f = (horario.split("-", 1) + [""])[:2]
    _franja_row = execute_query_single(
        """SELECT franja_id FROM franja_horaria
           WHERE label = ?
             AND LEFT(CONVERT(varchar, hora_inicio, 108), 5) = ?
             AND LEFT(CONVERT(varchar, hora_fin, 108), 5) = ?""",
        (jornada, hora_i.strip(), hora_f.strip()),
    )
    if not _franja_row:
        raise ValueError(f"Franja no encontrada: label='{jornada}' horario='{horario}'")
    franja_id = _franja_row[0]

    usuario_row = execute_query_single("SELECT usuario_id FROM usuario WHERE nombre = ?", (usuario_creador,))
    usuario_id = usuario_row[0] if usuario_row else None
    
    # Insertar solicitud DENTRO de la transacción
    solicitud_id = txn.insert_return_id(
        """
        INSERT INTO solicitudes 
        (unidad_id, fecha, franja_id, area_id, actividad_id, lugar_id, tipo_solicitud, 
         cupos_solicitados, estado, created_by_usuario_id)
        OUTPUT INSERTED.solicitud_id
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (unidad_id, fecha_actividad, franja_id, area_id, actividad_id, lugar_id, 
         tipo_solicitud, cantidad_usuarios, ESTADO_BORRADOR, usuario_id)
    )
    
    if not solicitud_id:
        raise ValueError("No se pudo crear la solicitud")
    
    return solicitud_id


def _guardar_operadores_en_transaccion(txn, operadores, solicitud_id):
    """
    Guarda operadores dentro de una transacción (llamada internamente).
    Retorna la cantidad de operadores guardados.
    """
    from app.database import execute_query_single
    
    operadores_guardados = 0
    
    for operador in operadores:
        try:
            # Obtener o crear usuario en solicitud
            cedula = operador.get("cedula")
            nombre_op = operador.get("nombre", f"Operador {cedula}")
            
            query_insert = """
            INSERT INTO usuarios_solicitud 
            (solicitud_id, nombre, documento, correo, cedula, unidad, codigo_operador)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            
            txn.execute(
                query_insert,
                (
                    solicitud_id,
                    nombre_op,
                    operador.get("documento", cedula),
                    operador.get("correo", f"no-email-{cedula}@local.invalid"),
                    cedula,
                    operador.get("unidad", ""),
                    operador.get("codigo_operador", ""),
                )
            )
            operadores_guardados += 1
        except Exception as e:
            db_logger.warning(f"Error guardando operador {operador.get('nombre')}: {e}")
            # Continuar con los siguientes operadores (no romper transacción)
    
    return operadores_guardados


def actualizar_estado_solicitud(solicitud_id, nuevo_estado):
    """
    Actualiza el estado de una solicitud
    
    Args:
        solicitud_id: ID de la solicitud
        nuevo_estado: Nuevo estado (Pendiente, Aprobada, Rechazada, Completada)
    """
    try:
        Solicitud.update_estado(solicitud_id, nuevo_estado)
        app_logger.info(f"Solicitud {solicitud_id} estado actualizado a: {nuevo_estado}")
    except Exception as e:
        db_logger.error(f"Error actualizando estado: {e}")
        raise