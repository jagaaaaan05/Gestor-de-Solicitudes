"""
Rutas del panel administrador
Gestiona solicitudes, cupos y estadísticas
"""
import re
from flask import Blueprint, render_template, request, session, redirect, url_for
from app.database import execute_query, execute_query_single, execute_insert_return_id, execute_update, get_connection
from app.models.usuario_model import Solicitud, Cupo, CupoDiario
from app.services.solicitud_service import actualizar_estado_solicitud
from app.services.solicitud_service import invalidate_catalogos_cache
from app.services.rbac_service import (
    list_roles,
    create_role,
    update_role,
    delete_role,
    list_modulos_y_permisos,
    set_role_permissions,
    set_admin_roles,
    set_user_roles,
    get_permissions_for_admin,
    list_admin_roles,
    get_permissions_for_user,
    list_user_roles,
)
from app.services.matriz_cupos_service import (
    UNIDADES_FIJAS,
    ensure_unidades_fijas,
    obtener_matriz,
    guardar_borrador,
    publicar_matriz,
    list_matrices_publicadas,
    eliminar_matriz,
)
from app.services.audit_service import log_audit_event
from app.services.solicitud_window_service import get_window_config, update_window_config
from KERNEL.security import (
    require_admin,
    require_permission,
    hash_password,
    rotate_csrf_token,
    rate_limit,
    validate_json_payload,
)
from KERNEL.responses import success, error
from KERNEL.logger import app_logger

admin_bp = Blueprint("admin", __name__)

# ===== VALIDATION PATTERNS =====

EMAIL_PATTERN = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
HORA_EN_PUNTO_PATTERN = r'^([01]?\d|2[0-3]):00$'
CODIGO_ROL_PATTERN = r'^[A-Za-z0-9_.-]{2,64}$'

def validar_email(email):
    """Valida formato de email."""
    if not email or not re.match(EMAIL_PATTERN, email.strip()):
        raise ValueError("Email inválido")
    return email.strip().lower()

def validar_hora_en_punto(hora):
    """Valida que la hora esté en punto (ej: 8:00, 10:00)."""
    if not hora or not re.match(HORA_EN_PUNTO_PATTERN, hora.strip()):
        raise ValueError("La hora debe ser en punto (ej: 8:00, 10:00)")
    return hora.strip()

def validar_codigo_rol(codigo):
    """Valida código de rol."""
    if not codigo or not re.match(CODIGO_ROL_PATTERN, codigo.strip()):
        raise ValueError("Código de rol debe ser alfanumérico (2-64 caracteres)")
    return codigo.strip().upper()


@admin_bp.route("/", methods=["GET"])
def admin_root():
    """Redirect /admin/ → /admin/panel for convenience."""
    return redirect(url_for("admin.panel"))


def _audit_admin_change(accion, entidad, entidad_id=None, payload=None):
    admin_id = session.get("admin_id")
    meta = {
        "actor_admin_id": admin_id,
        "actor_admin_username": session.get("admin_username"),
    }
    if payload:
        meta.update(payload)

    log_audit_event(
        accion=accion,
        entidad=entidad,
        entidad_id=entidad_id,
        payload=meta,
        actor_usuario_id=None,
        ip=request.headers.get("X-Forwarded-For", request.remote_addr),
        user_agent=request.headers.get("User-Agent"),
    )


def _is_admin_master_session():
    """Valida que la sesion actual pertenezca al rol ADMIN_MASTER."""
    if session.get("admin_username") == "admin_master":
        return True

    roles = session.get("roles") or []
    for role in roles:
        if isinstance(role, dict) and role.get("codigo") == "ADMIN_MASTER":
            return True
    return False


def _refresh_current_session_rbac():
    """Refresca roles/permisos de la sesion actual despues de cambios RBAC."""
    admin_id = session.get("admin_id")
    usuario_id = session.get("usuario_id")

    if admin_id:
        roles = list_admin_roles(admin_id)
        permissions = get_permissions_for_admin(admin_id)
        # Compatibilidad legacy: admin sin roles/permisos conserva acceso total.
        if not permissions and not roles:
            permissions = ["*"]
        session["roles"] = roles
        session["permissions"] = permissions
        return

    if usuario_id:
        session["roles"] = list_user_roles(usuario_id)
        session["permissions"] = get_permissions_for_user(usuario_id)


def _update_role_permissions_transactional(rol_id, permiso_ids):
    """Actualiza permisos de rol dentro de una sola transaccion SQL."""
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM rol_permiso WHERE rol_id = ?", (rol_id,))
        for permiso_id in permiso_ids:
            cursor.execute(
                "INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (?, ?)",
                (rol_id, permiso_id),
            )
        conn.commit()
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if conn is not None:
            conn.close()

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Ruta legacy de login admin: redirige al login unificado."""
    if request.method == "GET":
        return redirect(url_for("auth.login_general"), code=302)
    return redirect(url_for("auth.login_general"), code=307)

@admin_bp.route("/panel", methods=["GET"])
@require_permission("admin.panel.view")
def panel():
    """
    Panel principal de administrador
    """
    try:
        solicitudes = Solicitud.get_all()
        cupos = Cupo.get_all()
        cupos_diarios = CupoDiario.get_all()
        
        # Estadísticas generales
        total_solicitudes = len(solicitudes)
        total_usuarios = sum(s.get("cantidad_usuarios", 0) for s in solicitudes)
        
        # Total cupos disponibles (generales + diarios)
        total_cupos_generales = sum(c.get("cupos_disponibles", 0) for c in cupos)
        total_cupos_diarios = sum(cd.get("cupos_disponibles", 0) for cd in cupos_diarios)
        total_cupos = total_cupos_generales + total_cupos_diarios
        
        total_cupos_usados = sum(c.get("cupos_usados", 0) for c in cupos)
        
        return render_template(
            "admin_panel.html",
            total_solicitudes=total_solicitudes,
            total_usuarios=total_usuarios,
            total_cupos=total_cupos,
            total_cupos_usados=total_cupos_usados,
            solicitudes=solicitudes
        )
    except Exception as e:
        app_logger.error(f"Error en panel admin: {e}")
        return render_template("admin_panel.html", error=f"Error interno del servidor: {str(e)}"), 500

@admin_bp.route("/solicitudes", methods=["GET"])
@require_permission("solicitud.view")
def ver_solicitudes():
    """
    Listado de todas las solicitudes
    """
    try:
        solicitudes = Solicitud.get_all()
        return render_template("admin_solicitudes.html", solicitudes=solicitudes)
    except Exception as e:
        app_logger.error(f"Error listando solicitudes: {e}")
        return render_template("admin_solicitudes.html", error=f"Error interno del servidor: {str(e)}"), 500

@admin_bp.route("/solicitud/<int:solicitud_id>", methods=["GET"])
@require_permission("solicitud.view")
def ver_solicitud_detalle(solicitud_id):
    """
    Detalle de una solicitud con sus usuarios
    """
    try:
        from app.models.usuario_model import UsuarioSolicitud
        
        solicitud = Solicitud.get_by_id(solicitud_id)
        if not solicitud:
            return render_template("admin_solicitud_detalle.html", error="Solicitud no encontrada"), 404
        
        usuarios = UsuarioSolicitud.get_by_solicitud_id(solicitud_id)
        
        return render_template(
            "admin_solicitud_detalle.html",
            solicitud=solicitud,
            usuarios=usuarios
        )
    except Exception as e:
        app_logger.error(f"Error obteniendo solicitud: {e}")
        return render_template("admin_solicitud_detalle.html", error=f"Error interno del servidor: {str(e)}"), 500

@admin_bp.route("/solicitud/<int:solicitud_id>/estado", methods=["POST"])
@require_permission("solicitud.edit")
def actualizar_solicitud_estado(solicitud_id):
    """
    Actualiza el estado de una solicitud
    """
    try:
        nuevo_estado = request.form.get("estado", "")
        
        if not nuevo_estado:
            from flask import flash
            flash('Estado requerido', 'error')
            return redirect(url_for("admin.ver_solicitud_detalle", solicitud_id=solicitud_id))
        
        actualizar_estado_solicitud(solicitud_id, nuevo_estado)
        
        return redirect(url_for("admin.ver_solicitud_detalle", solicitud_id=solicitud_id))
    except Exception as e:
        app_logger.error(f"Error actualizando estado: {e}")
        from flask import flash
        flash(f'Error interno del servidor: {str(e)}', 'error')
        return redirect(url_for("admin.ver_solicitud_detalle", solicitud_id=solicitud_id))

@admin_bp.route("/cupos", methods=["GET", "POST"])
@require_permission("matriz.view")
def gestionar_cupos():
    """Ruta legacy: redirige a la matriz de cupos vigente."""
    return redirect(url_for("admin.matriz_cupos"))

@admin_bp.route("/estadisticas", methods=["GET"])
@require_permission("estadistica.view")
def estadisticas():
    """
    Dashboard de estadísticas
    """
    try:
        from datetime import datetime

        solicitudes = Solicitud.get_all()
        cupos_list = Cupo.get_all()
        cupos_diarios = CupoDiario.get_all()

        estadisticas_unidades = {}

        for cupo in cupos_list:
            unidad = cupo["unidad"]
            if unidad not in estadisticas_unidades:
                estadisticas_unidades[unidad] = {
                    "cupos_generales": 0,
                    "cupos_diarios": 0,
                    "cupos_disponibles": 0,
                    "cupos_usados": 0,
                    "total_solicitudes": 0,
                    "total_usuarios": 0,
                    "solicitudes_pendientes": 0,
                    "ocupacion_pct": 0,
                }
            estadisticas_unidades[unidad]["cupos_generales"] += cupo["cupos_disponibles"]
            estadisticas_unidades[unidad]["cupos_disponibles"] += cupo["cupos_disponibles"]
            estadisticas_unidades[unidad]["cupos_usados"] += cupo["cupos_usados"]

        for cupo_diario in cupos_diarios:
            unidad = cupo_diario["unidad"]
            if unidad not in estadisticas_unidades:
                estadisticas_unidades[unidad] = {
                    "cupos_generales": 0,
                    "cupos_diarios": 0,
                    "cupos_disponibles": 0,
                    "cupos_usados": 0,
                    "total_solicitudes": 0,
                    "total_usuarios": 0,
                    "solicitudes_pendientes": 0,
                    "ocupacion_pct": 0,
                }
            estadisticas_unidades[unidad]["cupos_diarios"] += cupo_diario["cupos_disponibles"]
            estadisticas_unidades[unidad]["cupos_disponibles"] += cupo_diario["cupos_disponibles"]

        for unidad, stats in estadisticas_unidades.items():
            solicitudes_unidad = [s for s in solicitudes if s["unidad"] == unidad]
            stats["total_solicitudes"] = len(solicitudes_unidad)
            stats["total_usuarios"] = sum(s.get("cantidad_usuarios", 0) for s in solicitudes_unidad)
            stats["solicitudes_pendientes"] = len(
                [s for s in solicitudes_unidad if (s.get("estado") or "").lower() == "pendiente"]
            )
            capacidad_visible = stats["cupos_disponibles"] + stats["total_usuarios"]
            stats["ocupacion_pct"] = round(
                (stats["total_usuarios"] / capacidad_visible) * 100, 1
            ) if capacidad_visible else 0

        solicitudes_por_fecha = {}
        for solicitud in solicitudes:
            fecha = solicitud.get("fecha_actividad") or solicitud.get("fecha")
            if isinstance(fecha, str):
                fecha = datetime.fromisoformat(fecha).date()
            else:
                fecha = fecha.date() if hasattr(fecha, 'date') else fecha

            fecha_str = str(fecha)
            if fecha_str not in solicitudes_por_fecha:
                solicitudes_por_fecha[fecha_str] = []
            solicitudes_por_fecha[fecha_str].append(solicitud)

        cupos_diarios_por_fecha = {}
        for cupo_diario in cupos_diarios:
            fecha = cupo_diario.get("fecha")
            fecha_str = str(fecha)
            cupos_diarios_por_fecha[fecha_str] = cupos_diarios_por_fecha.get(fecha_str, 0) + cupo_diario.get("cupos_disponibles", 0)

        resumen_fechas = []
        for fecha, solicitudes_fecha in sorted(solicitudes_por_fecha.items(), reverse=True):
            total_usuarios_fecha = sum(s.get("cantidad_usuarios", 0) for s in solicitudes_fecha)
            cupos_fecha = cupos_diarios_por_fecha.get(fecha, 0)
            resumen_fechas.append({
                "fecha": fecha,
                "total_solicitudes": len(solicitudes_fecha),
                "total_usuarios": total_usuarios_fecha,
                "cupos_diarios": cupos_fecha,
                "balance": cupos_fecha - total_usuarios_fecha,
            })

        estados_solicitudes = {
            "Pendiente": len([s for s in solicitudes if (s.get("estado") or "").lower() == "pendiente"]),
            "Aprobada": len([s for s in solicitudes if (s.get("estado") or "").lower() == "aprobada"]),
            "Rechazada": len([s for s in solicitudes if (s.get("estado") or "").lower() == "rechazada"]),
            "Completada": len([s for s in solicitudes if (s.get("estado") or "").lower() == "completada"]),
        }

        top_unidades = sorted(
            estadisticas_unidades.items(),
            key=lambda item: item[1]["total_usuarios"],
            reverse=True,
        )[:5]

        total_cupos_generales = sum(c["cupos_disponibles"] for c in cupos_list)
        total_cupos_diarios = sum(cd["cupos_disponibles"] for cd in cupos_diarios)
        total_cupos = total_cupos_generales + total_cupos_diarios
        total_usuarios = sum(s.get("cantidad_usuarios", 0) for s in solicitudes)
        ocupacion_global = round((total_usuarios / (total_usuarios + total_cupos)) * 100, 1) if (total_usuarios + total_cupos) else 0

        return render_template(
            "admin_estadisticas.html",
            estadisticas_unidades=estadisticas_unidades,
            solicitudes_por_fecha=solicitudes_por_fecha,
            total_solicitudes=len(solicitudes),
            total_cupos=total_cupos,
            total_cupos_generales=total_cupos_generales,
            total_cupos_diarios=total_cupos_diarios,
            total_usuarios=total_usuarios,
            ocupacion_global=ocupacion_global,
            estados_solicitudes=estados_solicitudes,
            resumen_fechas=resumen_fechas,
            top_unidades=top_unidades,
            proximos_cupos_diarios=cupos_diarios[:10],
        )
    except Exception as e:
        app_logger.error(f"Error generando estadísticas: {e}")
        return render_template("admin_estadisticas.html", error=f"Error interno del servidor: {str(e)}"), 500

@admin_bp.route("/logout", methods=["GET"])
def logout():
    """
    Legacy admin logout – delegates to auth.logout so session clearing
    and audit logging happen in a single place.
    FIX: [auth] Previous implementation cleared the session directly without
    emitting an audit log. Now redirects to the canonical auth.logout route.
    """
    return redirect(url_for("auth.logout"))

# API Routes para gestión interactiva

@admin_bp.route("/api/unidades", methods=["GET"])
@require_admin
def api_get_unidades():
    """
    API: Obtener todas las unidades funcionales
    """
    try:
        from app.models.usuario_model import UnidadFuncional
        from app.database import execute_query

        unidades = UnidadFuncional.get_all()

        cupos_rows = execute_query("SELECT unidad, cupos_disponibles FROM cupos")
        cupos_por_unidad = {row[0]: row[1] for row in cupos_rows}

        for unidad in unidades:
            unidad["cupos_generales"] = cupos_por_unidad.get(unidad["nombre"], 0)

        return success(unidades, "Unidades obtenidas")
    except Exception as e:
        app_logger.error(f"Error obteniendo unidades: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)

@admin_bp.route("/api/unidades", methods=["POST"])
@require_admin
def api_create_unidad():
    """
    API: Crear nueva unidad funcional
    """
    try:
        from app.models.usuario_model import UnidadFuncional
        data = request.get_json()
        nombre = data.get("nombre", "").strip()
        descripcion = data.get("descripcion", "").strip()
        # FIX: [validation] int() conversion without try/except would raise ValueError
        # and bubble up as a 500. Validate numeric input explicitly.
        try:
            cupos_generales = int(data.get("cupos_generales", 0))
        except (TypeError, ValueError):
            return error("cupos_generales debe ser un número entero", status_code=400)

        if not nombre or cupos_generales < 0:
            return error("Datos invalidos", status_code=400)

        unidad_id = UnidadFuncional.create(nombre, descripcion or None)
        Cupo.create(nombre, cupos_generales)
        invalidate_catalogos_cache()

        return success({"id": unidad_id}, "Unidad creada", status_code=201)
    except Exception as e:
        app_logger.error(f"Error creando unidad: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)

@admin_bp.route("/api/unidades/<int:unidad_id>", methods=["PUT"])
@require_admin
def api_update_unidad(unidad_id):
    """
    API: Actualizar unidad funcional
    """
    try:
        from app.models.usuario_model import UnidadFuncional
        from app.database import execute_update

        data = request.get_json()
        nombre = data.get("nombre", "").strip()
        descripcion = data.get("descripcion", "").strip()
        # FIX: [validation] Guarded int() conversion for cupos_generales in update endpoint
        try:
            cupos_generales = int(data.get("cupos_generales", 0))
        except (TypeError, ValueError):
            return error("cupos_generales debe ser un número entero", status_code=400)

        unidad_actual = UnidadFuncional.get_by_id(unidad_id)
        if not unidad_actual:
            return error("Unidad no encontrada", status_code=404)
        
        if not nombre or cupos_generales < 0:
            return error("Datos invalidos", status_code=400)
        
        UnidadFuncional.update(unidad_id, nombre, descripcion or None)

        nombre_anterior = unidad_actual["nombre"]
        if nombre_anterior != nombre:
            execute_update("UPDATE cupos SET unidad = ? WHERE unidad = ?", (nombre, nombre_anterior))

        if Cupo.get_by_unidad(nombre):
            Cupo.update_cupos(nombre, cupos_generales)
        else:
            Cupo.create(nombre, cupos_generales)

        invalidate_catalogos_cache()

        return success(None, "Unidad actualizada")
    except Exception as e:
        app_logger.error(f"Error actualizando unidad: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)

@admin_bp.route("/api/unidades/<int:unidad_id>", methods=["DELETE"])
@require_admin
def api_delete_unidad(unidad_id):
    """
    API: Eliminar unidad funcional
    Con CASCADE: elimina todas las referencias asociadas (solicitudes, cupos, etc.)
    """
    try:
        from app.models.usuario_model import UnidadFuncional
        from app.database import execute_update, execute_query_single

        unidad_actual = UnidadFuncional.get_by_id(unidad_id)
        if not unidad_actual:
            return error("Unidad no encontrada", status_code=404)

        # Log auditoría de lo que se va a eliminar
        solicitudes_count = execute_query_single(
            "SELECT COUNT(1) FROM solicitudes WHERE unidad_id = ?",
            (unidad_id,)
        )[0]
        
        # Eliminar: CASCADE se encarga de las referencias
        execute_update("DELETE FROM cupos WHERE unidad = ?", (unidad_actual["nombre"],))
        UnidadFuncional.delete(unidad_id)
        invalidate_catalogos_cache()
        
        _audit_admin_change(
            "config.unidad.delete",
            "unidad_funcional",
            unidad_id,
            {
                "nombre": unidad_actual["nombre"],
                "codigo": unidad_actual["codigo"],
                "solicitudes_eliminadas": solicitudes_count,
                "nota": "Eliminación en cascada - referencias removidas automáticamente"
            }
        )
        
        return success(None, f"Unidad eliminada (se eliminaron {solicitudes_count} solicitudes asociadas)")
    except Exception as e:
        app_logger.error(f"Error eliminando unidad: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)

@admin_bp.route("/api/cupos-diarios", methods=["GET"])
@require_admin
def api_get_cupos_diarios():
    """
    API: Obtener todos los cupos diarios
    """
    try:
        cupos_diarios = CupoDiario.get_all()
        return success(cupos_diarios, "Cupos diarios obtenidos")
    except Exception as e:
        app_logger.error(f"Error obteniendo cupos diarios: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)

@admin_bp.route("/api/cupos-diarios", methods=["POST"])
@require_admin
def api_create_cupo_diario():
    """
    API: Crear nuevo cupo diario
    """
    try:
        data = request.get_json()
        unidad = data.get("unidad", "").strip()
        fecha = data.get("fecha", "")
        cupos_disponibles = int(data.get("cupos_disponibles", 0))
        area = data.get("area", "").strip() or None
        actividad = data.get("actividad", "").strip() or None
        
        if not unidad or not fecha or cupos_disponibles < 0:
            return error("Datos invalidos", status_code=400)
        
        CupoDiario.create_or_update(unidad, fecha, cupos_disponibles, area, actividad)
        return success(None, "Cupo diario creado", status_code=201)
    except Exception as e:
        app_logger.error(f"Error creando cupo diario: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)

@admin_bp.route("/api/cupos-diarios/<int:cupo_id>", methods=["PUT"])
@require_admin
def api_update_cupo_diario(cupo_id):
    """
    API: Actualizar cupo diario
    """
    try:
        data = request.get_json()
        unidad = data.get("unidad", "").strip()
        fecha = data.get("fecha", "")
        cupos_disponibles = int(data.get("cupos_disponibles", 0))
        area = data.get("area", "").strip() or None
        actividad = data.get("actividad", "").strip() or None
        
        if not unidad or not fecha or cupos_disponibles < 0:
            return error("Datos invalidos", status_code=400)
        
        # Actualizar directamente usando el ID
        from app.database import execute_update, execute_query_single
        
        # Obtener IDs
        unidad_id = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE nombre = ?", (unidad,))[0]
        if area:
            area_id = execute_query_single("SELECT area_id FROM area WHERE nombre = ?", (area,))[0]
        else:
            area_id = execute_query_single("SELECT MIN(area_id) FROM area")[0]
        if actividad:
            actividad_id = execute_query_single("SELECT actividad_id FROM actividad WHERE nombre = ?", (actividad,))[0]
        else:
            actividad_id = execute_query_single("SELECT MIN(actividad_id) FROM actividad")[0]
        
        query = """
        UPDATE cupos_diarios
        SET unidad_id = ?, fecha = ?, area_id = ?, actividad_id = ?, cupos_disponibles = ?
        WHERE cupo_diario_id = ?
        """
        execute_update(query, (unidad_id, fecha, area_id, actividad_id, cupos_disponibles, cupo_id))
        
        return success(None, "Cupo diario actualizado")
    except Exception as e:
        app_logger.error(f"Error actualizando cupo diario: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)

@admin_bp.route("/api/cupos-diarios/<int:cupo_id>", methods=["DELETE"])
@require_admin
def api_delete_cupo_diario(cupo_id):
    """
    API: Eliminar cupo diario
    """
    try:
        # Para eliminar, necesitamos obtener el cupo y luego usar una query DELETE
        cupos_diarios = CupoDiario.get_all()
        cupo = next((c for c in cupos_diarios if c["id"] == cupo_id), None)
        if not cupo:
            return error("Cupo no encontrado", status_code=404)
        
        from app.database import execute_update
        query = """
        DELETE FROM cupos_diarios
        WHERE cupo_diario_id = ?
        """
        execute_update(query, (cupo_id,))
        
        return success(None, "Cupo diario eliminado")
    except Exception as e:
        app_logger.error(f"Error eliminando cupo diario: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/areas", methods=["GET"])
@require_admin
def api_get_areas():
    """API: Obtener todas las areas."""
    try:
        rows = execute_query("SELECT area_id, nombre FROM area ORDER BY nombre")
        areas = [{"id": row[0], "nombre": row[1]} for row in rows]
        return success(areas, "Areas obtenidas")
    except Exception as e:
        app_logger.error(f"Error obteniendo areas: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/actividades", methods=["GET"])
@require_admin
def api_get_actividades():
    """API: Obtener todas las actividades."""
    try:
        rows = execute_query("SELECT actividad_id, nombre FROM actividad ORDER BY nombre")
        actividades = [{"id": row[0], "nombre": row[1]} for row in rows]
        return success(actividades, "Actividades obtenidas")
    except Exception as e:
        app_logger.error(f"Error obteniendo actividades: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/areas", methods=["POST"])
@require_admin
def api_create_area():
    """API: Crear nueva area."""
    try:
        data = request.get_json() or {}
        nombre = data.get("nombre", "").strip()

        if not nombre:
            return error("El nombre del area es obligatorio", status_code=400)

        existente = execute_query_single("SELECT area_id FROM area WHERE nombre = ?", (nombre,))
        if existente:
            return error("Ya existe un area con ese nombre", status_code=400)

        area_id = execute_insert_return_id(
            "INSERT INTO area (nombre) OUTPUT INSERTED.area_id VALUES (?)",
            (nombre,)
        )
        invalidate_catalogos_cache()
        return success({"id": area_id, "nombre": nombre}, "Area creada", status_code=201)
    except Exception as e:
        app_logger.error(f"Error creando area: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/areas/<int:area_id>", methods=["PUT"])
@require_admin
def api_update_area(area_id):
    """API: Actualizar area."""
    try:
        data = request.get_json() or {}
        nombre = data.get("nombre", "").strip()

        if not nombre:
            return error("El nombre del area es obligatorio", status_code=400)

        actual = execute_query_single("SELECT area_id FROM area WHERE area_id = ?", (area_id,))
        if not actual:
            return error("Area no encontrada", status_code=404)

        repetida = execute_query_single(
            "SELECT area_id FROM area WHERE nombre = ? AND area_id <> ?",
            (nombre, area_id)
        )
        if repetida:
            return error("Ya existe un area con ese nombre", status_code=400)

        execute_update("UPDATE area SET nombre = ? WHERE area_id = ?", (nombre, area_id))
        invalidate_catalogos_cache()
        return success(None, "Area actualizada")
    except Exception as e:
        app_logger.error(f"Error actualizando area: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/areas/<int:area_id>", methods=["DELETE"])
@require_admin
def api_delete_area(area_id):
    """API: Eliminar area. Con CASCADE: elimina referencias asociadas."""
    try:
        actual = execute_query_single("SELECT area_id, nombre FROM area WHERE area_id = ?", (area_id,))
        if not actual:
            return error("Area no encontrada", status_code=404)

        # Contar referencias para auditoría
        en_solicitudes = execute_query_single(
            "SELECT COUNT(1) FROM solicitudes WHERE area_id = ?",
            (area_id,)
        )[0]
        en_cupos = execute_query_single(
            "SELECT COUNT(1) FROM cupos_diarios WHERE area_id = ?",
            (area_id,)
        )[0]
        en_matriz = execute_query_single(
            "SELECT COUNT(1) FROM matriz_cupos_area WHERE area_id = ?",
            (area_id,)
        )[0]

        # Eliminar: CASCADE se encarga de las referencias
        execute_update("DELETE FROM area WHERE area_id = ?", (area_id,))
        invalidate_catalogos_cache()
        
        _audit_admin_change(
            "config.area.delete",
            "area",
            area_id,
            {
                "nombre": actual[1],
                "solicitudes_eliminadas": en_solicitudes,
                "cupos_diarios_eliminados": en_cupos,
                "matriz_registros_eliminados": en_matriz,
                "nota": "Eliminación en cascada - referencias removidas automáticamente"
            }
        )
        
        return success(
            None,
            f"Area eliminada (se eliminaron {en_solicitudes} solicitudes, {en_cupos} cupos diarios, {en_matriz} registros de matriz)"
        )
    except Exception as e:
        app_logger.error(f"Error eliminando area: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/actividades", methods=["POST"])
@require_admin
def api_create_actividad():
    """API: Crear nueva actividad."""
    try:
        data = request.get_json() or {}
        nombre = data.get("nombre", "").strip()

        if not nombre:
            return error("El nombre de la actividad es obligatorio", status_code=400)

        existente = execute_query_single("SELECT actividad_id FROM actividad WHERE nombre = ?", (nombre,))
        if existente:
            return error("Ya existe una actividad con ese nombre", status_code=400)

        actividad_id = execute_insert_return_id(
            "INSERT INTO actividad (nombre) OUTPUT INSERTED.actividad_id VALUES (?)",
            (nombre,)
        )
        invalidate_catalogos_cache()
        return success({"id": actividad_id, "nombre": nombre}, "Actividad creada", status_code=201)
    except Exception as e:
        app_logger.error(f"Error creando actividad: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/actividades/<int:actividad_id>", methods=["PUT"])
@require_admin
def api_update_actividad(actividad_id):
    """API: Actualizar actividad."""
    try:
        data = request.get_json() or {}
        nombre = data.get("nombre", "").strip()

        if not nombre:
            return error("El nombre de la actividad es obligatorio", status_code=400)

        actual = execute_query_single("SELECT actividad_id FROM actividad WHERE actividad_id = ?", (actividad_id,))
        if not actual:
            return error("Actividad no encontrada", status_code=404)

        repetida = execute_query_single(
            "SELECT actividad_id FROM actividad WHERE nombre = ? AND actividad_id <> ?",
            (nombre, actividad_id)
        )
        if repetida:
            return error("Ya existe una actividad con ese nombre", status_code=400)

        execute_update("UPDATE actividad SET nombre = ? WHERE actividad_id = ?", (nombre, actividad_id))
        invalidate_catalogos_cache()
        return success(None, "Actividad actualizada")
    except Exception as e:
        app_logger.error(f"Error actualizando actividad: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/actividades/<int:actividad_id>", methods=["DELETE"])
@require_admin
def api_delete_actividad(actividad_id):
    """API: Eliminar actividad. Con CASCADE: elimina referencias asociadas."""
    try:
        actual = execute_query_single("SELECT actividad_id, nombre FROM actividad WHERE actividad_id = ?", (actividad_id,))
        if not actual:
            return error("Actividad no encontrada", status_code=404)

        # Contar referencias para auditoría
        en_solicitudes = execute_query_single(
            "SELECT COUNT(1) FROM solicitudes WHERE actividad_id = ?",
            (actividad_id,)
        )[0]
        en_cupos = execute_query_single(
            "SELECT COUNT(1) FROM cupos_diarios WHERE actividad_id = ?",
            (actividad_id,)
        )[0]
        en_matriz = execute_query_single(
            "SELECT COUNT(1) FROM actividad_area WHERE actividad_id = ?",
            (actividad_id,)
        )[0]

        # Eliminar: CASCADE se encarga de las referencias
        execute_update("DELETE FROM actividad WHERE actividad_id = ?", (actividad_id,))
        invalidate_catalogos_cache()
        
        _audit_admin_change(
            "config.actividad.delete",
            "actividad",
            actividad_id,
            {
                "nombre": actual[1],
                "solicitudes_eliminadas": en_solicitudes,
                "cupos_diarios_eliminados": en_cupos,
                "actividad_area_eliminados": en_matriz,
                "nota": "Eliminación en cascada - referencias removidas automáticamente"
            }
        )
        
        return success(
            None,
            f"Actividad eliminada (se eliminaron {en_solicitudes} solicitudes, {en_cupos} cupos diarios, {en_matriz} relaciones)"
        )
    except Exception as e:
        app_logger.error(f"Error eliminando actividad: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/configuracion", methods=["GET"])
@require_permission("config.view")
def configuracion():
    """Ruta base de configuración - muestra menú con opciones disponibles."""
    return render_template("admin_configuracion_menu.html")


# FIX: [Bug 2] Dedicated routes for Configuracion menu entries (no hash/scroll navigation).
@admin_bp.route("/configuracion/usuarios", methods=["GET"])
@require_permission("config.view")
def configuracion_usuarios():
    return render_template("admin_configuracion_usuarios.html")


# FIX: [Bug 2] Dedicated routes for Configuracion menu entries (no hash/scroll navigation).
@admin_bp.route("/configuracion/roles", methods=["GET"])
@require_permission("config.view")
def configuracion_roles():
    return render_template("admin_configuracion_roles.html")


# FIX: [Bug 2] Dedicated routes for Configuracion menu entries (no hash/scroll navigation).
@admin_bp.route("/configuracion/permisos", methods=["GET"])
@require_permission("config.view")
def configuracion_permisos():
    # FIX: [Problem 2] Redirect to RBAC roles matrix (interactive roles x permissions assignment)
    return redirect(url_for("admin.configuracion_roles"))


# FIX: [Bug 2] Dedicated routes for Configuracion menu entries (no hash/scroll navigation).
@admin_bp.route("/configuracion/ajustes", methods=["GET"])
@require_permission("config.view")
def configuracion_ajustes():
    return render_template("admin_configuracion_ajustes.html")


# FIX: [Bug 2] Dedicated routes for nested Catalogos entries.
@admin_bp.route("/configuracion/catalogos/areas", methods=["GET"])
@require_permission("config.view")
def configuracion_catalogos_areas():
    return render_template("admin_configuracion_catalogos_areas.html")


# FIX: [Bug 2] Dedicated routes for nested Catalogos entries.
@admin_bp.route("/configuracion/catalogos/lugares", methods=["GET"])
@require_permission("config.view")
def configuracion_catalogos_lugares():
    return render_template("admin_configuracion_catalogos_lugares.html")


# FIX: [Bug 2] Dedicated routes for nested Catalogos entries.
@admin_bp.route("/configuracion/catalogos/franjas", methods=["GET"])
@require_permission("config.view")
def configuracion_catalogos_franjas():
    return render_template("admin_configuracion_catalogos_franjas.html")


# FIX: [Bug 2] Dedicated routes for nested Catalogos entries.
@admin_bp.route("/configuracion/catalogos/unidades", methods=["GET"])
@require_permission("config.view")
def configuracion_catalogos_unidades():
    return render_template("admin_configuracion_catalogos_unidades.html")


# FIX: [Bug 2] Dedicated routes for nested Catalogos entries.
@admin_bp.route("/configuracion/catalogos/actividades", methods=["GET"])
@require_permission("config.view")
def configuracion_catalogos_actividades():
    return render_template("admin_configuracion_catalogos_actividades.html")


@admin_bp.route("/matriz-cupos", methods=["GET"])
@require_permission("matriz.view")
def matriz_cupos():
    """Vista de gestion de matriz de cupos."""
    ensure_unidades_fijas()
    return render_template("admin_matriz_cupos.html", unidades_fijas=UNIDADES_FIJAS)


@admin_bp.route("/auditoria", methods=["GET"])
@require_permission("admin.panel.view")
def auditoria():
    """Vista de auditoria de cambios administrativos."""
    return render_template("admin_auditoria.html")


@admin_bp.route("/api/auditoria", methods=["GET"])
@require_permission("admin.panel.view")
def api_get_auditoria():
    try:
        fecha_desde = (request.args.get("fecha_desde") or "").strip()
        fecha_hasta = (request.args.get("fecha_hasta") or "").strip()
        accion = (request.args.get("accion") or "").strip()
        entidad = (request.args.get("entidad") or "").strip()
        actor = (request.args.get("actor") or "").strip()
        limit = int(request.args.get("limit") or 200)
        limit = max(1, min(limit, 500))

        where = []
        params = []

        if fecha_desde:
            where.append("CONVERT(date, al.created_at) >= ?")
            params.append(fecha_desde)
        if fecha_hasta:
            where.append("CONVERT(date, al.created_at) <= ?")
            params.append(fecha_hasta)
        if accion:
            where.append("al.accion LIKE ?")
            params.append(f"%{accion}%")
        if entidad:
            where.append("al.entidad LIKE ?")
            params.append(f"%{entidad}%")
        if actor:
            where.append("a.usuario LIKE ?")
            params.append(f"%{actor}%")

        where_sql = f"WHERE {' AND '.join(where)}" if where else ""

        query = f"""
        SELECT TOP {limit}
            al.audit_id,
            al.created_at,
            al.accion,
            al.entidad,
            al.entidad_id,
            al.payload_json,
            al.ip,
            al.user_agent,
            a.usuario
        FROM audit_log al
        LEFT JOIN administradores a ON a.id = TRY_CAST(al.actor_usuario_id AS INT)
        {where_sql}
        ORDER BY al.audit_id DESC
        """

        rows = execute_query(query, tuple(params) if params else None)
        data = []
        for row in rows:
            data.append(
                {
                    "id": row[0],
                    "created_at": str(row[1]),
                    "accion": row[2],
                    "entidad": row[3],
                    "entidad_id": row[4],
                    "payload_json": row[5],
                    "ip": row[6],
                    "user_agent": row[7],
                    "actor": row[8],
                }
            )

        return success(data, "Auditoria obtenida")
    except Exception as e:
        app_logger.error(f"Error consultando auditoria: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/permisos", methods=["GET"])
@require_permission("config.view")
def api_get_permisos():
    try:
        return success(list_modulos_y_permisos(), "Permisos obtenidos")
    except Exception as e:
        app_logger.error(f"Error consultando permisos: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/solicitud-ventana", methods=["GET"])
@require_permission("config.view")
def api_get_solicitud_ventana():
    try:
        return success(get_window_config(), "Configuracion de ventana de solicitudes")
    except Exception as e:
        app_logger.error(f"Error consultando ventana de solicitudes: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/solicitud-ventana", methods=["PUT"])
@require_permission("config.edit")
@rate_limit(30, 60, methods=["PUT"])
def api_update_solicitud_ventana():
    try:
        payload = validate_json_payload(
            request.get_json() or {},
            {
                "dia_inicio": {"type": "int", "required": True, "min": 1, "max": 7},
                "dia_fin": {"type": "int", "required": True, "min": 1, "max": 7},
                "hora_inicio": {"type": "time", "default": "00:00"},
                "hora_fin": {"type": "time", "default": "23:59"},
                "habilitado": {"type": "bool", "default": True},
                "fecha_cierre": {"type": "date", "default": None},
            },
            allow_unknown=False,
        )

        cfg = update_window_config(
            dia_inicio=payload["dia_inicio"],
            dia_fin=payload["dia_fin"],
            hora_inicio=payload.get("hora_inicio", "00:00"),
            hora_fin=payload.get("hora_fin", "23:59"),
            habilitado=payload.get("habilitado", True),
            updated_by_admin_id=session.get("admin_id"),
            fecha_cierre=payload.get("fecha_cierre"),
        )

        _audit_admin_change(
            "config.solicitud_ventana.update",
            "config_solicitud_ventana",
            1,
            {
                "dia_inicio": payload["dia_inicio"],
                "dia_fin": payload["dia_fin"],
                "hora_inicio": payload.get("hora_inicio", "00:00"),
                "hora_fin": payload.get("hora_fin", "23:59"),
                "habilitado": payload.get("habilitado", True),
                "fecha_cierre": payload.get("fecha_cierre"),
            },
        )
        return success(cfg, "Ventana de solicitudes actualizada")
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error actualizando ventana de solicitudes: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/roles", methods=["GET"])
@require_permission("config.view")
def api_get_roles():
    try:
        return success(list_roles(), "Roles obtenidos")
    except Exception as e:
        app_logger.error(f"Error consultando roles: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/roles/matriz", methods=["GET"])
@require_permission("config.view")
def api_get_roles_matriz():
    """Retorna estructura completa de matriz RBAC: roles, permisos y asignaciones."""
    try:
        roles_rows = execute_query(
            """
            SELECT rol_id, codigo, nombre, activo
            FROM rol
            WHERE activo = 1
            ORDER BY CASE WHEN codigo = 'ADMIN_MASTER' THEN 0 ELSE 1 END, nombre
            """
        )
        permisos_rows = execute_query(
            """
            SELECT p.permiso_id, m.codigo AS modulo, m.nombre AS modulo_nombre, p.accion
            FROM permiso p
            INNER JOIN modulo m ON m.modulo_id = p.modulo_id
            WHERE p.activo = 1 AND m.activo = 1
            ORDER BY m.codigo, p.accion
            """
        )
        matrix_rows = execute_query(
            """
            SELECT rp.rol_id, rp.permiso_id
            FROM rol_permiso rp
            INNER JOIN rol r ON r.rol_id = rp.rol_id
            WHERE r.activo = 1
            """
        )

        roles_data = [
            {
                "id": int(row[0]),
                "codigo": row[1],
                "nombre": row[2],
                "activo": bool(row[3]),
            }
            for row in roles_rows
        ]
        permissions_data = [
            {
                "id": int(row[0]),
                "codigo": f"{row[1]}.{row[3]}",
                "modulo": row[1],
                "modulo_nombre": row[2],
                "accion": row[3],
            }
            for row in permisos_rows
        ]

        matrix = {str(role["id"]): [] for role in roles_data}
        for row in matrix_rows:
            role_id = str(int(row[0]))
            permiso_id = int(row[1])
            matrix.setdefault(role_id, []).append(permiso_id)

        return success(
            {
                "roles": roles_data,
                "permissions": permissions_data,
                "matrix": matrix,
            },
            "Matriz RBAC obtenida",
        )
    except Exception as e:
        app_logger.error(f"Error consultando matriz RBAC: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/roles/matriz/update", methods=["POST"])
@require_permission("config.edit")
@rate_limit(60, 60, methods=["POST"])
def api_update_roles_matriz():
    """Actualiza asignaciones de permisos para un rol desde la matriz interactiva."""
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede cambiar permisos", status_code=403)

        payload = validate_json_payload(
            request.get_json() or {},
            {
                "role_id": {"type": "int", "required": True, "min": 1},
                "permission_ids": {"type": "list", "required": True, "item_type": "int"},
            },
            allow_unknown=False,
        )

        role_id = int(payload["role_id"])
        permission_ids = sorted(set(int(pid) for pid in (payload.get("permission_ids") or [])))

        role_row = execute_query_single(
            "SELECT rol_id, codigo, nombre, activo FROM rol WHERE rol_id = ?",
            (role_id,),
        )
        if not role_row:
            return error("Rol no encontrado", status_code=404)
        if not bool(role_row[3]):
            return error("No se puede modificar un rol inactivo", status_code=400)

        if not permission_ids:
            return error("No se puede dejar un rol sin permisos", status_code=400)

        valid_rows = execute_query(
            "SELECT permiso_id FROM permiso WHERE permiso_id IN ({})".format(
                ",".join("?" for _ in permission_ids)
            ),
            tuple(permission_ids),
        )
        valid_ids = {int(r[0]) for r in valid_rows}
        if len(valid_ids) != len(permission_ids):
            return error("Se enviaron permisos inválidos", status_code=400)

        role_code = role_row[1]
        if role_code == "ADMIN_MASTER":
            critical_rows = execute_query(
                """
                SELECT m.codigo + '.' + p.accion AS codigo_permiso
                FROM permiso p
                INNER JOIN modulo m ON m.modulo_id = p.modulo_id
                WHERE p.permiso_id IN ({})
                """.format(",".join("?" for _ in permission_ids)),
                tuple(permission_ids),
            )
            selected_codes = {str(r[0]) for r in critical_rows}
            required_codes = {"admin.panel.view", "config.view", "config.edit"}
            missing_critical = sorted(required_codes - selected_codes)
            if missing_critical:
                return error(
                    "No se puede desasignar permiso crítico de ADMIN_MASTER",
                    status_code=400,
                    details={"missing_permissions": missing_critical},
                )

        _update_role_permissions_transactional(role_id, permission_ids)
        rotate_csrf_token()
        _refresh_current_session_rbac()
        _audit_admin_change(
            "config.role.permissions.update",
            "rol",
            role_id,
            {
                "codigo": role_code,
                "nombre": role_row[2],
                "permission_ids": permission_ids,
            },
        )
        return success(
            {
                "role_id": role_id,
                "permission_ids": permission_ids,
            },
            "Permisos de rol actualizados",
        )
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error actualizando matriz RBAC: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/roles", methods=["POST"])
@require_permission("config.create")
@rate_limit(20, 60, methods=["POST"])
def api_create_role():
    try:
        payload = validate_json_payload(
            request.get_json() or {},
            {
                "codigo": {"type": "str", "required": True, "min_length": 2, "max_length": 64, "pattern": r"[A-Za-z0-9_.-]+"},
                "nombre": {"type": "str", "required": True, "min_length": 2, "max_length": 120},
                "activo": {"type": "bool", "default": True},
                "permiso_ids": {"type": "list", "item_type": "int", "default": []},
            },
            allow_unknown=False,
        )

        try:
            payload["codigo"] = validar_codigo_rol(payload["codigo"])
        except ValueError as e:
            return error(str(e), status_code=400)

        role_id = create_role(payload["codigo"], payload["nombre"], payload.get("activo", True))
        permiso_ids = payload.get("permiso_ids") or []
        set_role_permissions(role_id, permiso_ids)
        rotate_csrf_token()
        _audit_admin_change(
            "config.role.create",
            "rol",
            role_id,
            {
                "codigo": payload["codigo"],
                "nombre": payload["nombre"],
                "activo": payload.get("activo", True),
                "permiso_ids": permiso_ids,
            },
        )
        return success({"id": role_id}, "Rol creado", status_code=201)
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error creando rol: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/roles/<int:rol_id>", methods=["PUT"])
@require_permission("config.edit")
@rate_limit(30, 60, methods=["PUT"])
def api_update_role(rol_id):
    try:
        payload = validate_json_payload(
            request.get_json() or {},
            {
                "codigo": {"type": "str", "required": True, "min_length": 2, "max_length": 64, "pattern": r"[A-Za-z0-9_.-]+"},
                "nombre": {"type": "str", "required": True, "min_length": 2, "max_length": 120},
                "activo": {"type": "bool", "default": True},
                "permiso_ids": {"type": "list", "item_type": "int"},
            },
            allow_unknown=False,
        )

        update_role(rol_id, payload["codigo"], payload["nombre"], payload.get("activo", True))
        if "permiso_ids" in payload:
            set_role_permissions(rol_id, payload.get("permiso_ids") or [])
            rotate_csrf_token()
            _refresh_current_session_rbac()
        _audit_admin_change(
            "config.role.update",
            "rol",
            rol_id,
            {
                "codigo": payload["codigo"],
                "nombre": payload["nombre"],
                "activo": payload.get("activo", True),
                "permiso_ids": payload.get("permiso_ids") if "permiso_ids" in payload else None,
            },
        )
        return success(
            {
                "session_roles": [r.get("id") for r in (session.get("roles") or []) if isinstance(r, dict)],
                "session_permissions": session.get("permissions") or [],
            },
            "Rol actualizado",
        )
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error actualizando rol: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/roles/<int:rol_id>", methods=["DELETE"])
@require_permission("config.delete")
@rate_limit(15, 60, methods=["DELETE"])
def api_delete_role(rol_id):
    try:
        if (execute_query_single("SELECT COUNT(1) FROM admin_rol WHERE rol_id = ?", (rol_id,))[0]) > 0:
            return error("No se puede eliminar el rol porque esta asignado a administradores", status_code=400)
        delete_role(rol_id)
        rotate_csrf_token()
        _audit_admin_change("config.role.delete", "rol", rol_id, None)
        return success(None, "Rol eliminado")
    except Exception as e:
        app_logger.error(f"Error eliminando rol: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/administradores", methods=["GET"])
@require_permission("admin.manage_users")
def api_get_administradores():
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede ver administradores", status_code=403)

        rows = execute_query(
            """
            SELECT a.id, a.usuario, a.email, a.activo, a.ultimo_login,
                   r.rol_id, r.codigo, r.nombre
            FROM administradores a
            LEFT JOIN admin_rol ar ON ar.admin_id = a.id
            LEFT JOIN rol r ON r.rol_id = ar.rol_id
            ORDER BY a.usuario, r.nombre
            """
        )

        admins = {}
        for row in rows:
            admin_id = row[0]
            if admin_id not in admins:
                admins[admin_id] = {
                    "id": admin_id,
                    "usuario": row[1],
                    "email": row[2],
                    "activo": bool(row[3]),
                    "ultimo_login": str(row[4]) if row[4] else None,
                    "roles": [],
                }
            if row[5]:
                admins[admin_id]["roles"].append({"id": row[5], "codigo": row[6], "nombre": row[7]})

        return success(list(admins.values()), "Administradores obtenidos")
    except Exception as e:
        app_logger.error(f"Error consultando administradores: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/administradores", methods=["POST"])
@require_admin
@rate_limit(10, 60, methods=["POST"])
def api_create_administrador():
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede crear administradores", status_code=403)

        payload = validate_json_payload(
            request.get_json() or {},
            {
                "usuario": {"type": "str", "required": True, "min_length": 3, "max_length": 60, "pattern": r"[A-Za-z0-9_.-]+"},
                "email": {"type": "str", "max_length": 120},
                "password": {"type": "str", "required": True, "min_length": 8, "max_length": 128},
                "role_ids": {"type": "list", "item_type": "int", "required": True, "min_items": 1},
            },
            allow_unknown=False,
        )

        usuario = payload["usuario"]
        try:
            email = validar_email(payload.get("email") or "")
        except ValueError as e:
            return error(str(e), status_code=400)
        password = payload["password"]
        role_ids = payload["role_ids"]

        if execute_query_single("SELECT id FROM administradores WHERE usuario = ?", (usuario,)):
            return error("Ya existe un administrador con ese usuario", status_code=400)

        if email and execute_query_single("SELECT id FROM administradores WHERE email = ?", (email,)):
            return error("Ya existe un administrador con ese email", status_code=400)

        password_hash = hash_password(password)
        admin_id = execute_insert_return_id(
            """
            INSERT INTO administradores (usuario, password_hash, email, activo)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, 1)
            """,
            (usuario, password_hash, email),
        )

        set_admin_roles(admin_id, role_ids)
        rotate_csrf_token()
        _audit_admin_change(
            "config.admin.create",
            "administradores",
            admin_id,
            {"usuario": usuario, "email": email, "role_ids": role_ids},
        )
        return success({"id": admin_id}, "Administrador creado", status_code=201)
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error creando administrador: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/administradores/<int:admin_id>", methods=["PUT"])
@require_admin
@rate_limit(20, 60, methods=["PUT"])
def api_update_administrador(admin_id):
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede editar administradores", status_code=403)

        payload = validate_json_payload(
            request.get_json() or {},
            {
                "usuario": {"type": "str", "required": True, "min_length": 3, "max_length": 60, "pattern": r"[A-Za-z0-9_.-]+"},
                "email": {"type": "str", "max_length": 120},
                "password": {"type": "str", "max_length": 128},
                "activo": {"type": "bool", "default": True},
                "role_ids": {"type": "list", "item_type": "int", "required": True, "min_items": 1},
            },
            allow_unknown=False,
        )

        usuario = payload["usuario"]
        email = payload.get("email") or None
        password = payload.get("password")
        activo = 1 if bool(payload.get("activo", True)) else 0
        role_ids = payload.get("role_ids", [])

        current = execute_query_single("SELECT id, usuario FROM administradores WHERE id = ?", (admin_id,))
        if not current:
            return error("Administrador no encontrado", status_code=404)

        if not usuario:
            return error("Usuario es obligatorio", status_code=400)

        if execute_query_single(
            "SELECT id FROM administradores WHERE usuario = ? AND id <> ?",
            (usuario, admin_id),
        ):
            return error("Ya existe un administrador con ese usuario", status_code=400)

        if email and execute_query_single(
            "SELECT id FROM administradores WHERE email = ? AND id <> ?",
            (email, admin_id),
        ):
            return error("Ya existe un administrador con ese email", status_code=400)

        if current[1] == "admin_master" and usuario != "admin_master":
            return error("No se puede cambiar el usuario de admin_master", status_code=400)

        if current[1] == "admin_master" and activo == 0:
            return error("No se puede desactivar admin_master", status_code=400)

        # Validar roles para admin_master
        if current[1] == "admin_master":
            role_codes = []
            for role_id in role_ids:
                role_row = execute_query_single("SELECT codigo FROM rol WHERE rol_id = ?", (role_id,))
                if role_row:
                    role_codes.append(role_row[0])
            if "ADMIN_MASTER" not in role_codes:
                return error("admin_master debe conservar el rol ADMIN_MASTER", status_code=400)

        execute_update(
            "UPDATE administradores SET usuario = ?, email = ?, activo = ? WHERE id = ?",
            (usuario, email, activo, admin_id),
        )

        if password is not None and str(password).strip():
            if len(str(password)) < 8:
                return error("La contraseña debe tener al menos 8 caracteres", status_code=400)
            execute_update(
                "UPDATE administradores SET password_hash = ? WHERE id = ?",
                (hash_password(str(password)), admin_id),
            )

        if not role_ids:
            return error("Debe asignar al menos un rol", status_code=400)
        
        set_admin_roles(admin_id, role_ids)
        rotate_csrf_token()
        if session.get("admin_id") == admin_id:
            _refresh_current_session_rbac()

        _audit_admin_change(
            "config.admin.update",
            "administradores",
            admin_id,
            {
                "usuario": usuario,
                "email": email,
                "activo": bool(activo),
                "password_actualizada": bool(password),
                "role_ids": role_ids,
            },
        )
        return success(None, "Administrador actualizado")
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error actualizando administrador: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/administradores/<int:admin_id>", methods=["DELETE"])
@require_permission("admin.manage_users")
@rate_limit(10, 60, methods=["DELETE"])
def api_delete_administrador(admin_id):
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede eliminar administradores", status_code=403)

        current = execute_query_single("SELECT id, usuario FROM administradores WHERE id = ?", (admin_id,))
        if not current:
            return error("Administrador no encontrado", status_code=404)

        if current[1] == "admin_master":
            return error("No se puede eliminar admin_master", status_code=400)

        if session.get("admin_id") == admin_id:
            return error("No puedes eliminar tu propia cuenta activa", status_code=400)

        execute_update("DELETE FROM administradores WHERE id = ?", (admin_id,))
        rotate_csrf_token()
        _audit_admin_change(
            "config.admin.delete",
            "administradores",
            admin_id,
            {"usuario": current[1]},
        )
        return success(None, "Administrador eliminado")
    except Exception as e:
        app_logger.error(f"Error eliminando administrador: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/usuarios-credenciales", methods=["GET"])
@require_permission("admin.manage_users")
def api_get_usuarios_credenciales():
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede ver credenciales de usuarios", status_code=403)

        rows = execute_query(
            """
            SELECT u.usuario_id, u.email, u.nombre, u.apellido, u.activo, u.last_login_at,
                   r.rol_id, r.codigo, r.nombre
            FROM usuario u
            LEFT JOIN usuario_rol ur ON ur.usuario_id = u.usuario_id
            LEFT JOIN rol r ON r.rol_id = ur.rol_id
            ORDER BY u.email, r.nombre
            """
        )

        users = {}
        for row in rows:
            usuario_id = row[0]
            if usuario_id not in users:
                users[usuario_id] = {
                    "id": usuario_id,
                    "email": row[1],
                    "nombre": row[2],
                    "apellido": row[3],
                    "activo": bool(row[4]),
                    "ultimo_login": str(row[5]) if row[5] else None,
                    "roles": [],
                }
            if row[6]:
                users[usuario_id]["roles"].append({"id": row[6], "codigo": row[7], "nombre": row[8]})

        return success(list(users.values()), "Credenciales de usuarios obtenidas")
    except Exception as e:
        app_logger.error(f"Error consultando usuarios credenciales: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/usuarios-credenciales", methods=["POST"])
@require_admin
@rate_limit(10, 60, methods=["POST"])
def api_create_usuario_credencial():
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede crear credenciales de usuarios", status_code=403)

        payload = validate_json_payload(
            request.get_json() or {},
            {
                "email": {"type": "str", "required": True, "max_length": 120},
                "nombre": {"type": "str", "required": True, "min_length": 2, "max_length": 80},
                "apellido": {"type": "str", "required": True, "min_length": 2, "max_length": 80},
                "password": {"type": "str", "required": True, "min_length": 8, "max_length": 128},
                "role_ids": {"type": "list", "item_type": "int", "required": True, "min_items": 1},
            },
            allow_unknown=False,
        )

        email = payload["email"].lower()
        nombre = payload["nombre"]
        apellido = payload["apellido"]
        password = payload["password"]
        role_ids = payload["role_ids"]

        if "@" not in email or "." not in email:
            return error("Email invalido", status_code=400)

        if execute_query_single("SELECT usuario_id FROM usuario WHERE email = ?", (email,)):
            return error("Ya existe un usuario con ese email", status_code=400)

        role_codes = []
        for role_id in role_ids:
            role_row = execute_query_single("SELECT codigo FROM rol WHERE rol_id = ?", (role_id,))
            if role_row:
                role_codes.append(role_row[0])
        if "ADMIN_MASTER" in role_codes:
            return error("No se puede asignar rol ADMIN_MASTER a un usuario operativo", status_code=400)

        usuario_id = execute_insert_return_id(
            """
            INSERT INTO usuario (email, nombre, apellido, password_hash, estado, activo, must_change_password, created_at, updated_at)
            OUTPUT INSERTED.usuario_id
            VALUES (?, ?, ?, ?, ?, 1, 1, SYSUTCDATETIME(), SYSUTCDATETIME())
            """,
            (email, nombre, apellido, hash_password(password), "ACTIVE"),
        )

        set_user_roles(usuario_id, role_ids)
        rotate_csrf_token()
        _audit_admin_change(
            "config.user.create",
            "usuario",
            usuario_id,
            {"email": email, "nombre": nombre, "apellido": apellido, "role_ids": role_ids},
        )
        return success({"id": usuario_id}, "Credenciales de usuario creadas", status_code=201)
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error creando credenciales de usuario: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/usuarios-credenciales/<int:usuario_id>", methods=["PUT"])
@require_admin
@rate_limit(20, 60, methods=["PUT"])
def api_update_usuario_credencial(usuario_id):
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede editar credenciales de usuarios", status_code=403)

        payload = validate_json_payload(
            request.get_json() or {},
            {
                "email": {"type": "str", "required": True, "max_length": 120},
                "nombre": {"type": "str", "required": True, "min_length": 2, "max_length": 80},
                "apellido": {"type": "str", "required": True, "min_length": 2, "max_length": 80},
                "password": {"type": "str", "max_length": 128},
                "activo": {"type": "bool", "default": True},
                "role_ids": {"type": "list", "item_type": "int", "required": True, "min_items": 1},
            },
            allow_unknown=False,
        )

        email = payload["email"].lower()
        nombre = payload["nombre"]
        apellido = payload["apellido"]
        password = payload.get("password")
        activo = 1 if bool(payload.get("activo", True)) else 0
        role_ids = payload.get("role_ids", [])

        current = execute_query_single("SELECT usuario_id FROM usuario WHERE usuario_id = ?", (usuario_id,))
        if not current:
            return error("Usuario no encontrado", status_code=404)

        if "@" not in email or "." not in email:
            return error("Email invalido", status_code=400)

        if execute_query_single(
            "SELECT usuario_id FROM usuario WHERE email = ? AND usuario_id <> ?",
            (email, usuario_id),
        ):
            return error("Ya existe un usuario con ese email", status_code=400)

        execute_update(
            "UPDATE usuario SET email = ?, nombre = ?, apellido = ?, activo = ?, estado = ?, updated_at = SYSUTCDATETIME() WHERE usuario_id = ?",
            (email, nombre, apellido, activo, "ACTIVE" if activo else "DISABLED", usuario_id),
        )

        if password is not None and str(password).strip():
            if len(str(password)) < 8:
                return error("La contraseña debe tener al menos 8 caracteres", status_code=400)
            execute_update(
                "UPDATE usuario SET password_hash = ?, must_change_password = 1, updated_at = SYSUTCDATETIME() WHERE usuario_id = ?",
                (hash_password(str(password)), usuario_id),
            )

        if not role_ids:
            return error("Debe asignar al menos un rol", status_code=400)
        
        role_codes = []
        for role_id in role_ids:
            role_row = execute_query_single("SELECT codigo FROM rol WHERE rol_id = ?", (role_id,))
            if role_row:
                role_codes.append(role_row[0])
        if "ADMIN_MASTER" in role_codes:
            return error("No se puede asignar rol ADMIN_MASTER a un usuario operativo", status_code=400)

        set_user_roles(usuario_id, role_ids)
        rotate_csrf_token()
        if session.get("usuario_id") == usuario_id:
            _refresh_current_session_rbac()

        _audit_admin_change(
            "config.user.update",
            "usuario",
            usuario_id,
            {
                "email": email,
                "nombre": nombre,
                "apellido": apellido,
                "activo": bool(activo),
                "password_actualizada": bool(password),
                "role_ids": role_ids,
            },
        )
        return success(None, "Credenciales de usuario actualizadas")
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error actualizando credenciales de usuario: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/usuarios-credenciales/<int:usuario_id>", methods=["DELETE"])
@require_permission("admin.manage_users")
@rate_limit(10, 60, methods=["DELETE"])
def api_delete_usuario_credencial(usuario_id):
    try:
        if not _is_admin_master_session():
            return error("Solo ADMIN_MASTER puede eliminar credenciales de usuarios", status_code=403)

        current = execute_query_single("SELECT usuario_id, email FROM usuario WHERE usuario_id = ?", (usuario_id,))
        if not current:
            return error("Usuario no encontrado", status_code=404)

        execute_update("DELETE FROM usuario WHERE usuario_id = ?", (usuario_id,))
        rotate_csrf_token()
        _audit_admin_change(
            "config.user.delete",
            "usuario",
            usuario_id,
            {"email": current[1]},
        )
        return success(None, "Credenciales de usuario eliminadas")
    except Exception as e:
        app_logger.error(f"Error eliminando credenciales de usuario: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/lugares", methods=["GET"])
@require_permission("config.view")
def api_get_lugares():
    try:
        rows = execute_query("SELECT lugar_id, nombre, activo FROM lugar ORDER BY nombre")
        data = [{"id": row[0], "nombre": row[1], "activo": bool(row[2])} for row in rows]
        return success(data, "Lugares obtenidos")
    except Exception as e:
        app_logger.error(f"Error obteniendo lugares: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/lugares", methods=["POST"])
@require_permission("config.create")
def api_create_lugar():
    try:
        data = request.get_json() or {}
        nombre = (data.get("nombre") or "").strip()
        if not nombre:
            return error("Nombre obligatorio", status_code=400)
        if execute_query_single("SELECT lugar_id FROM lugar WHERE nombre = ?", (nombre,)):
            return error("Ya existe un lugar con ese nombre", status_code=400)
        lugar_id = execute_insert_return_id(
            "INSERT INTO lugar (nombre, activo) OUTPUT INSERTED.lugar_id VALUES (?, 1)",
            (nombre,),
        )
        invalidate_catalogos_cache()
        _audit_admin_change("config.lugar.create", "lugar", lugar_id, {"nombre": nombre})
        return success({"id": lugar_id, "nombre": nombre}, "Lugar creado", status_code=201)
    except Exception as e:
        app_logger.error(f"Error creando lugar: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/lugares/<int:lugar_id>", methods=["PUT"])
@require_permission("config.edit")
def api_update_lugar(lugar_id):
    try:
        data = request.get_json() or {}
        nombre = (data.get("nombre") or "").strip()
        activo = 1 if bool(data.get("activo", True)) else 0
        if not nombre:
            return error("Nombre obligatorio", status_code=400)
        execute_update("UPDATE lugar SET nombre = ?, activo = ? WHERE lugar_id = ?", (nombre, activo, lugar_id))
        invalidate_catalogos_cache()
        _audit_admin_change("config.lugar.update", "lugar", lugar_id, {"nombre": nombre, "activo": bool(activo)})
        return success(None, "Lugar actualizado")
    except Exception as e:
        app_logger.error(f"Error actualizando lugar: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/lugares/<int:lugar_id>", methods=["DELETE"])
@require_permission("config.delete")
def api_delete_lugar(lugar_id):
    """API: Eliminar lugar. Con CASCADE: elimina referencias asociadas."""
    try:
        lugar = execute_query_single("SELECT lugar_id, nombre FROM lugar WHERE lugar_id = ?", (lugar_id,))
        if not lugar:
            return error("Lugar no encontrado", status_code=404)
        
        en_solicitudes = execute_query_single("SELECT COUNT(1) FROM solicitudes WHERE lugar_id = ?", (lugar_id,))[0]
        
        # Eliminar: CASCADE se encarga de las referencias
        execute_update("DELETE FROM lugar WHERE lugar_id = ?", (lugar_id,))
        invalidate_catalogos_cache()
        
        _audit_admin_change(
            "config.lugar.delete",
            "lugar",
            lugar_id,
            {
                "nombre": lugar[1],
                "solicitudes_eliminadas": en_solicitudes,
                "nota": "Eliminación en cascada - referencias removidas automáticamente"
            }
        )
        return success(None, f"Lugar eliminado (se eliminaron {en_solicitudes} solicitudes asociadas)")
    except Exception as e:
        app_logger.error(f"Error eliminando lugar: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/franjas", methods=["GET"])
@require_permission("config.view")
def api_get_franjas():
    try:
        rows = execute_query(
            "SELECT franja_id, label, hora_inicio, hora_fin, orden, activo FROM franja_horaria ORDER BY hora_inicio"
        )
        data = [
            {
                "id": row[0],
                "label": row[1],
                "hora_inicio": str(row[2])[:5],
                "hora_fin": str(row[3])[:5],
                "orden": row[4],
                "activo": bool(row[5]),
            }
            for row in rows
        ]
        return success(data, "Franjas obtenidas")
    except Exception as e:
        app_logger.error(f"Error obteniendo franjas: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/franjas", methods=["POST"])
@require_permission("config.create")
def api_create_franja():
    try:
        data = request.get_json() or {}
        label = (data.get("label") or "").strip()
        hora_inicio = (data.get("hora_inicio") or "").strip()
        hora_fin = (data.get("hora_fin") or "").strip()
        orden = int(data.get("orden", 0))

        if not label:
            return error("Label es obligatorio", status_code=400)

        try:
            hora_inicio = validar_hora_en_punto(hora_inicio)
            hora_fin = validar_hora_en_punto(hora_fin)
        except ValueError as e:
            return error(str(e), status_code=400)

        franja_id = execute_insert_return_id(
            """
            INSERT INTO franja_horaria (label, hora_inicio, hora_fin, orden, activo)
            OUTPUT INSERTED.franja_id
            VALUES (?, ?, ?, ?, 1)
            """,
            (label, hora_inicio, hora_fin, orden),
        )
        invalidate_catalogos_cache()
        _audit_admin_change(
            "config.franja.create",
            "franja_horaria",
            franja_id,
            {"label": label, "hora_inicio": hora_inicio, "hora_fin": hora_fin, "orden": orden},
        )
        return success({"id": franja_id}, "Franja creada", status_code=201)
    except Exception as e:
        app_logger.error(f"Error creando franja: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/franjas/<int:franja_id>", methods=["PUT"])
@require_permission("config.edit")
def api_update_franja(franja_id):
    try:
        data = request.get_json() or {}
        label = (data.get("label") or "").strip()
        hora_inicio = (data.get("hora_inicio") or "").strip()
        hora_fin = (data.get("hora_fin") or "").strip()
        orden = int(data.get("orden", 0))
        activo = 1 if bool(data.get("activo", True)) else 0

        if not label or not hora_inicio or not hora_fin:
            return error("Label y horas son obligatorios", status_code=400)

        execute_update(
            "UPDATE franja_horaria SET label = ?, hora_inicio = ?, hora_fin = ?, orden = ?, activo = ? WHERE franja_id = ?",
            (label, hora_inicio, hora_fin, orden, activo, franja_id),
        )
        invalidate_catalogos_cache()
        _audit_admin_change(
            "config.franja.update",
            "franja_horaria",
            franja_id,
            {
                "label": label,
                "hora_inicio": hora_inicio,
                "hora_fin": hora_fin,
                "orden": orden,
                "activo": bool(activo),
            },
        )
        return success(None, "Franja actualizada")
    except Exception as e:
        app_logger.error(f"Error actualizando franja: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/franjas/<int:franja_id>", methods=["DELETE"])
@require_permission("config.delete")
def api_delete_franja(franja_id):
    """API: Eliminar franja. Con CASCADE: elimina referencias asociadas."""
    try:
        franja = execute_query_single(
            "SELECT franja_id, label FROM franja_horaria WHERE franja_id = ?",
            (franja_id,)
        )
        if not franja:
            return error("Franja no encontrada", status_code=404)
        
        en_solicitudes = execute_query_single("SELECT COUNT(1) FROM solicitudes WHERE franja_id = ?", (franja_id,))[0]
        en_matriz = execute_query_single("SELECT COUNT(1) FROM matriz_cupos_franja WHERE franja_id = ?", (franja_id,))[0]
        
        # Eliminar: CASCADE se encarga de las referencias
        execute_update("DELETE FROM franja_horaria WHERE franja_id = ?", (franja_id,))
        invalidate_catalogos_cache()
        
        _audit_admin_change(
            "config.franja.delete",
            "franja_horaria",
            franja_id,
            {
                "label": franja[1],
                "solicitudes_eliminadas": en_solicitudes,
                "matriz_registros_eliminados": en_matriz,
                "nota": "Eliminación en cascada - referencias removidas automáticamente"
            }
        )
        return success(
            None,
            f"Franja eliminada (se eliminaron {en_solicitudes} solicitudes, {en_matriz} registros de matriz)"
        )
    except Exception as e:
        app_logger.error(f"Error eliminando franja: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/matriz-cupos", methods=["GET"])
@require_permission("matriz.view")
def api_get_matriz_cupos():
    try:
        unidad = (request.args.get("unidad") or "").strip() or UNIDADES_FIJAS[0]
        semana_inicio = (request.args.get("semana_inicio") or "").strip() or None
        data = obtener_matriz(unidad, semana_inicio)
        return success(data, "Matriz obtenida")
    except Exception as e:
        app_logger.error(f"Error obteniendo matriz: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/matriz-cupos/borrador", methods=["POST"])
@require_permission("matriz.edit")
def api_guardar_borrador_matriz():
    try:
        data = request.get_json() or {}
        unidad = (data.get("unidad") or "").strip()
        semana_inicio = (data.get("semana_inicio") or "").strip()
        areas = data.get("areas") or []
        franjas = data.get("franjas") or []
        if not unidad or not semana_inicio:
            return error("Unidad y semana_inicio son obligatorios", status_code=400)

        matriz_id = guardar_borrador(
            unidad,
            semana_inicio,
            areas,
            franjas,
            admin_id=session.get("admin_id"),
        )
        _audit_admin_change(
            "matriz.borrador.save",
            "matriz_cupos_publicacion",
            matriz_id,
            {
                "unidad": unidad,
                "semana_inicio": semana_inicio,
                "areas_count": len(areas),
                "franjas_count": len(franjas),
            },
        )
        return success({"matriz_id": matriz_id}, "Borrador guardado")
    except Exception as e:
        app_logger.error(f"Error guardando borrador de matriz: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/matriz-cupos/publicar", methods=["POST"])
@require_permission("matriz.publish")
def api_publicar_matriz():
    try:
        data = request.get_json() or {}
        unidad = (data.get("unidad") or "").strip()
        semana_inicio = (data.get("semana_inicio") or "").strip()
        if not unidad or not semana_inicio:
            return error("Unidad y semana_inicio son obligatorios", status_code=400)

        matriz_id = publicar_matriz(unidad, semana_inicio, admin_id=session.get("admin_id"))
        _audit_admin_change(
            "matriz.publicar",
            "matriz_cupos_publicacion",
            matriz_id,
            {"unidad": unidad, "semana_inicio": semana_inicio},
        )
        return success({"matriz_id": matriz_id}, "Matriz publicada")
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.exception(
            "Error publicando matriz",
            extra={
                "unidad": (request.get_json(silent=True) or {}).get("unidad"),
                "semana_inicio": (request.get_json(silent=True) or {}).get("semana_inicio"),
                "admin_id": session.get("admin_id"),
            },
        )
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/matrices-publicadas", methods=["GET"])
@require_permission("matriz.view")
def api_get_matrices_publicadas():
    try:
        return success(list_matrices_publicadas(), "Matrices publicadas obtenidas")
    except Exception as e:
        app_logger.error(f"Error listando matrices publicadas: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/matrices-publicadas/<int:matriz_id>", methods=["DELETE"])
@require_permission("matriz.publish")
def api_delete_matriz_publicada(matriz_id):
    try:
        row = execute_query_single(
            "SELECT matriz_id, estado FROM matriz_cupos_publicacion WHERE matriz_id = ?",
            (matriz_id,),
        )
        if not row:
            return error("Matriz no encontrada", status_code=404)
        eliminar_matriz(matriz_id)
        _audit_admin_change("matriz.eliminar", "matriz_cupos_publicacion", matriz_id, None)
        return success(None, "Matriz eliminada")
    except Exception as e:
        app_logger.error(f"Error eliminando matriz {matriz_id}: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


# ============================================================================
# ENDPOINTS PARA GESTIONAR RESTRICCIONES POR USUARIO (usuario_unidad)
# ============================================================================

@admin_bp.route("/api/usuarios-restricciones", methods=["GET"])
@require_admin
def api_get_usuarios_restricciones():
    """Obtiene todos los usuarios operativos con sus restricciones de unidades."""
    try:
        rows = execute_query("""
            SELECT DISTINCT
                u.usuario_id,
                u.nombre,
                u.email,
                STUFF((
                    SELECT ', ' + uf.nombre
                    FROM usuario_unidad uu
                    INNER JOIN unidad_funcional uf ON uu.unidad_id = uf.unidad_id
                    WHERE uu.usuario_id = u.usuario_id
                    FOR XML PATH('')
                ), 1, 2, '') as unidades_asignadas
            FROM usuario u
            ORDER BY u.nombre
        """)
        
        data = []
        for row in rows:
            data.append({
                "usuario_id": row[0],
                "nombre": row[1],
                "email": row[2],
                "unidades": (row[3] or "").split(", ") if row[3] else []
            })
        
        return success(data, "Usuarios con restricciones obtenidos")
    except Exception as e:
        app_logger.error(f"Error obteniendo usuarios restricciones: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/usuarios-restricciones/<int:usuario_id>", methods=["GET"])
@require_admin
def api_get_usuario_restricciones(usuario_id):
    """Obtiene las unidades permitidas para un usuario específico."""
    try:
        # Verificar que el usuario existe
        user = execute_query_single("SELECT usuario_id, nombre FROM usuario WHERE usuario_id = ?", (usuario_id,))
        if not user:
            return error("Usuario no encontrado", status_code=404)
        
        # Obtener unidades asignadas
        rows = execute_query("""
            SELECT uu.unidad_id, uf.nombre
            FROM usuario_unidad uu
            INNER JOIN unidad_funcional uf ON uu.unidad_id = uf.unidad_id
            WHERE uu.usuario_id = ?
            ORDER BY uf.nombre
        """, (usuario_id,))
        
        unidades = [{"unidad_id": row[0], "nombre": row[1]} for row in rows]
        
        return success({
            "usuario_id": user[0],
            "nombre": user[1],
            "unidades": unidades
        }, "Restricciones del usuario obtenidas")
    except Exception as e:
        app_logger.error(f"Error obteniendo restricciones del usuario {usuario_id}: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/usuarios-restricciones/<int:usuario_id>", methods=["POST"])
@require_admin
@rate_limit(10, 60, methods=["POST"])
def api_assign_usuario_restricciones(usuario_id):
    """Asigna unidades permitidas a un usuario. Reemplaza asignaciones previas."""
    try:
        payload = validate_json_payload(
            request.get_json() or {},
            {
                "unidad_ids": {"type": "list", "item_type": "int", "required": True, "min_items": 1},
            },
            allow_unknown=False,
        )
        
        # Verificar que el usuario existe
        user = execute_query_single("SELECT usuario_id FROM usuario WHERE usuario_id = ?", (usuario_id,))
        if not user:
            return error("Usuario no encontrado", status_code=404)
        
        # Verificar que todas las unidades existen
        unidad_ids = payload["unidad_ids"]
        for unidad_id in unidad_ids:
            unidad = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE unidad_id = ?", (unidad_id,))
            if not unidad:
                return error(f"Unidad {unidad_id} no existe", status_code=400)
        
        # Eliminar asignaciones previas
        execute_update("DELETE FROM usuario_unidad WHERE usuario_id = ?", (usuario_id,))
        
        # Insertar nuevas asignaciones
        for unidad_id in unidad_ids:
            execute_update(
                "INSERT INTO usuario_unidad (usuario_id, unidad_id) VALUES (?, ?)",
                (usuario_id, unidad_id)
            )
        
        _audit_admin_change(
            "usuario.restricciones",
            "usuario_unidad",
            usuario_id,
            {"unidad_ids": unidad_ids}
        )
        
        return success(
            {"usuario_id": usuario_id, "unidad_ids": unidad_ids},
            "Restricciones de usuario actualizadas",
            status_code=201
        )
    except ValueError as ve:
        return error(str(ve), status_code=400)
    except Exception as e:
        app_logger.error(f"Error asignando restricciones al usuario {usuario_id}: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@admin_bp.route("/api/usuarios-restricciones/<int:usuario_id>", methods=["DELETE"])
@require_admin
@rate_limit(10, 60, methods=["DELETE"])
def api_delete_usuario_restricciones(usuario_id):
    """Elimina todas las restricciones de unidades para un usuario."""
    try:
        # Verificar que el usuario existe
        user = execute_query_single("SELECT usuario_id FROM usuario WHERE usuario_id = ?", (usuario_id,))
        if not user:
            return error("Usuario no encontrado", status_code=404)
        
        # Eliminar todas las asignaciones
        execute_update("DELETE FROM usuario_unidad WHERE usuario_id = ?", (usuario_id,))
        
        _audit_admin_change(
            "usuario.restricciones_eliminar",
            "usuario_unidad",
            usuario_id,
            None
        )
        
        return success(None, "Restricciones de usuario eliminadas")
    except Exception as e:
        app_logger.error(f"Error eliminando restricciones del usuario {usuario_id}: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)



