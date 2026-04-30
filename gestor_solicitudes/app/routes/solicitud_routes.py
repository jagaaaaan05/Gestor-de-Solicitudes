"""
Rutas para crear y gestionar solicitudes
Maneja carga de Excel y creación de solicitudes
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from flask import Blueprint, request, render_template, session, current_app, send_file
from werkzeug.utils import secure_filename
from app.services.solicitud_service import (
    procesar_solicitud_completa,
    obtener_catalogos_solicitud,
    obtener_disponibilidad_cupos,
)
from app.services.excel_service import (
    validar_archivo_excel,
    procesar_archivo_excel,
    generar_plantilla_excel,
    validar_restricciones_unidad_excel,
    normalizar_unidad,
)
from app.services.solicitud_window_service import is_submission_allowed, get_next_cycle_bounds, get_window_config
from KERNEL.responses import error, success, validation_error, business_error
from KERNEL.logger import app_logger
from KERNEL.security import require_permission, require_any_permission, rate_limit

solicitud_bp = Blueprint("solicitud", __name__)
BOGOTA_TZ = ZoneInfo("America/Bogota")


def _get_unidades_usuario(usuario_id):
    """Retorna la lista de nombres de unidades autorizadas para un usuario."""
    try:
        from app.database import execute_query
        rows = execute_query(
            """
            SELECT uf.nombre
            FROM usuario_unidad uu
            INNER JOIN unidad_funcional uf ON uf.unidad_id = uu.unidad_id
            WHERE uu.usuario_id = ?
            """,
            (usuario_id,),
        )
        return [row[0] for row in rows]
    except Exception:
        return []


def _contexto_formulario(form_data=None, **kwargs):
    """Arma el contexto base de la vista de solicitud."""
    contexto = obtener_catalogos_solicitud()
    contexto["form_data"] = form_data or {}
    next_start, next_end = get_next_cycle_bounds()
    cfg = get_window_config()

    dias = {
        1: "Lunes",
        2: "Martes",
        3: "Miercoles",
        4: "Jueves",
        5: "Viernes",
        6: "Sabado",
        7: "Domingo",
    }

    d_ini = dias.get(int(cfg.get("dia_inicio", 1) or 1), f"Dia {cfg.get('dia_inicio', 1)}")
    d_fin = dias.get(int(cfg.get("dia_fin", 7) or 7), f"Dia {cfg.get('dia_fin', 7)}")
    h_ini = cfg.get("hora_inicio") or "00:00"
    h_fin = cfg.get("hora_fin") or "23:59"

    resumen = f"De {d_ini} {h_ini} a {d_fin} {h_fin} (hora Bogota)"
    if cfg.get("fecha_cierre"):
        y, m, d = str(cfg.get("fecha_cierre")).split("-")
        resumen += f" | Cierre por fecha: {d}/{m}/{y}"

    contexto["next_week_start"] = next_start.isoformat()
    contexto["next_week_end"] = next_end.isoformat()
    contexto["solicitud_window_summary"] = resumen
    contexto["solicitud_window_enabled"] = bool(cfg.get("habilitado", True))
    contexto.update(kwargs)
    return contexto


def _fecha_proxima_semana_valida(fecha_actividad):
    """Valida que la fecha este dentro del siguiente ciclo operativo."""
    try:
        fecha = datetime.strptime(fecha_actividad, "%Y-%m-%d").date()
    except ValueError:
        return False, "Formato de fecha invalido. Use AAAA-MM-DD"

    inicio_semana, fin_semana = get_next_cycle_bounds()

    if fecha < inicio_semana:
        return False, (
            f"Solo puede seleccionar fechas de la proxima semana operativa "
            f"({inicio_semana.strftime('%d/%m/%Y')} a {fin_semana.strftime('%d/%m/%Y')})"
        )
    if fecha > fin_semana:
        return False, (
            f"Solo puede seleccionar fechas de la proxima semana operativa "
            f"({inicio_semana.strftime('%d/%m/%Y')} a {fin_semana.strftime('%d/%m/%Y')})"
        )
    return True, None


@solicitud_bp.route("/plantilla-excel", methods=["GET"])
@require_permission("solicitud.create")
def descargar_plantilla_excel():
    """Descarga plantilla oficial para cargue de operadores."""
    try:
        plantilla = generar_plantilla_excel()
        return send_file(
            plantilla,
            as_attachment=True,
            download_name="plantilla_operadores.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    except Exception as e:
        app_logger.error(f"Error generando plantilla de Excel: {e}")
        return error(f"No fue posible generar la plantilla: {str(e)}", status_code=500)

@solicitud_bp.route("/crear", methods=["GET", "POST"])
@require_permission("solicitud.create")
@rate_limit(20, 60, methods=["POST"])
def crear_solicitud():
    """Vista para crear una nueva solicitud"""
    if request.method == "GET":
        permitido, motivo = is_submission_allowed(
            auth_kind=session.get("auth_kind"),
            admin_username=session.get("admin_username"),
            roles=session.get("roles"),
        )
        return render_template(
            "crear_solicitud.html",
            **_contexto_formulario(
                can_submit=permitido,
                solicitud_window_message=motivo,
            ),
        )

    try:
        contexto = _contexto_formulario(request.form)

        permitido, motivo = is_submission_allowed(
            auth_kind=session.get("auth_kind"),
            admin_username=session.get("admin_username"),
            roles=session.get("roles"),
        )
        if not permitido:
            return render_template(
                "crear_solicitud.html",
                error=f"No es posible crear solicitudes ahora. {motivo}",
                can_submit=False,
                solicitud_window_message=motivo,
                **contexto,
            ), 403

        modo_solicitud = (request.form.get("modo_solicitud") or "archivo").strip().lower()
        operadores = []
        cantidad_solicitada = 0

        if modo_solicitud == "archivo":
            if "archivo_excel" not in request.files:
                return render_template(
                    "crear_solicitud.html",
                    error="Por favor seleccione un archivo Excel",
                    **contexto,
                ), 400

            archivo = request.files["archivo_excel"]
            if archivo.filename == "":
                return render_template(
                    "crear_solicitud.html",
                    error="Por favor seleccione un archivo Excel",
                    **contexto,
                ), 400

            es_valido, mensaje_error = validar_archivo_excel(archivo)
            if not es_valido:
                return render_template(
                    "crear_solicitud.html",
                    error=mensaje_error,
                    **contexto,
                ), 400

            upload_dir = current_app.config.get("UPLOAD_FOLDER", "uploads")
            os.makedirs(upload_dir, exist_ok=True)
            nombre_seguro = secure_filename(archivo.filename)
            nombre_archivo = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{nombre_seguro}"
            ruta_archivo = os.path.join(upload_dir, nombre_archivo)
            archivo.save(ruta_archivo)

            archivo_procesado = procesar_archivo_excel(ruta_archivo)
            if not archivo_procesado.get("exitoso"):
                return render_template(
                    "crear_solicitud.html",
                    error=f"Error procesando Excel: {archivo_procesado.get('error')}",
                    **contexto,
                ), 400

            operadores = archivo_procesado.get("operadores", [])
            if not operadores:
                return render_template(
                    "crear_solicitud.html",
                    error="El Excel no contiene filas validas. Verifique columnas y datos obligatorios.",
                    **contexto,
                ), 400
            cantidad_solicitada = len(operadores)
        elif modo_solicitud == "general":
            # Validación de cantidad_solicitada se ejecuta en el bloque de validación de tipos
            # (ver línea ~260+: validación mejorada de cantidad_general)
            operadores = []
        else:
            return render_template(
                "crear_solicitud.html",
                error="Modo de solicitud invalido",
                **contexto,
            ), 400

        # Datos de la solicitud
        fecha_actividad = request.form.get("fecha_actividad", "")
        franja = request.form.get("franja", "")

        if not fecha_actividad:
            return render_template(
                "crear_solicitud.html",
                error="La fecha de la actividad es requerida",
                **contexto,
            ), 400

        if not franja or "|" not in franja:
            return render_template(
                "crear_solicitud.html",
                error="Debe seleccionar una franja horaria válida (formato: jornada|horario)",
                **contexto,
            ), 400

        es_fecha_valida, fecha_error = _fecha_proxima_semana_valida(fecha_actividad)
        if not es_fecha_valida:
            return render_template(
                "crear_solicitud.html",
                error=fecha_error,
                **contexto,
            ), 400

        jornada, horario = franja.split("|", 1)

        # ----------------------------------------------------------------
        # Validación de tipos: cantidad_general debe ser número entero positivo
        # ----------------------------------------------------------------
        if modo_solicitud == "general":
            cantidad_str = (request.form.get("cantidad_general") or "0").strip()
            try:
                cantidad_solicitada = int(cantidad_str)
                if cantidad_solicitada < 1:
                    raise ValueError("La cantidad debe ser mayor a cero")
            except (ValueError, TypeError) as ve:
                return render_template(
                    "crear_solicitud.html",
                    error=f"Cantidad inválida: debe ser un número entero mayor a cero. Recibido: '{cantidad_str}'",
                    **contexto,
                ), 422
        
        # ================================================================
        # Validación de tipos: campo unidad no puede estar vacío
        # ================================================================
        unidad_sel = (request.form.get("unidad") or "").strip()
        if not unidad_sel:
            return render_template(
                "crear_solicitud.html",
                error="La unidad es obligatoria",
                **contexto,
            ), 422
        
        # ================================================================
        # Validación de tipos: campo área no puede estar vacío
        # ================================================================
        area_sel = (request.form.get("area") or "").strip()
        if not area_sel:
            return render_template(
                "crear_solicitud.html",
                error="El área es obligatoria",
                **contexto,
            ), 422
        
        # ================================================================
        # Validación de tipos: campo actividad no puede estar vacío
        # ================================================================
        actividad_sel = (request.form.get("actividad") or "").strip()
        if not actividad_sel:
            return render_template(
                "crear_solicitud.html",
                error="La actividad es obligatoria",
                **contexto,
            ), 422
        
        # ================================================================
        # Validación de tipos: campo lugar no puede estar vacío
        # ================================================================
        lugar_sel = (request.form.get("lugar") or "").strip()
        if not lugar_sel:
            return render_template(
                "crear_solicitud.html",
                error="El lugar es obligatorio",
                **contexto,
            ), 422

        solicitud_data = {
            "unidad": unidad_sel,
            "fecha_actividad": fecha_actividad,
            "usuario_creador": request.form.get("usuario_creador", "Anónimo"),
            "cantidad_usuarios": cantidad_solicitada,
            "area": area_sel,
            "actividad": actividad_sel,
            "lugar": lugar_sel,
            "jornada": jornada,
            "horario": horario,
            "tipo_solicitud": "ARCHIVO_USUARIOS" if modo_solicitud == "archivo" else "CUPOS_GENERAL",
        }

        # ----------------------------------------------------------------
        # RBAC: usuario solo puede registrar solicitudes para sus unidades.
        # ----------------------------------------------------------------
        if session.get("auth_kind") == "usuario":
            usuario_id = session.get("usuario_id")
            unidades_asignadas = _get_unidades_usuario(usuario_id)
            if unidades_asignadas:
                unidad_sel = solicitud_data["unidad"]
                if not any(
                    normalizar_unidad(u) == normalizar_unidad(unidad_sel)
                    for u in unidades_asignadas
                ):
                    return render_template(
                        "crear_solicitud.html",
                        error=(
                            f"No tiene permiso para crear solicitudes de la unidad "
                            f"'{unidad_sel}'. "
                            f"Sus unidades autorizadas son: {', '.join(unidades_asignadas)}."
                        ),
                        **contexto,
                    ), 403

        # ----------------------------------------------------------------
        # Validar contenido del Excel contra las restricciones de la unidad.
        # ----------------------------------------------------------------
        if modo_solicitud == "archivo" and locals().get("ruta_archivo"):
            valido_contenido, errores_contenido = validar_restricciones_unidad_excel(
                locals()["ruta_archivo"], solicitud_data["unidad"]
            )
            if not valido_contenido:
                primeros = errores_contenido[:20]
                resto = len(errores_contenido) - len(primeros)
                lineas = "\n".join(f"• {e}" for e in primeros)
                if resto > 0:
                    lineas += f"\n... y {resto} error(es) adicional(es)."
                return render_template(
                    "crear_solicitud.html",
                    error=(
                        f"El archivo no cumple con las restricciones de la unidad "
                        f"'{solicitud_data['unidad']}':\n{lineas}"
                    ),
                    **contexto,
                ), 400

        # Procesar solicitud completa
        resultado = procesar_solicitud_completa(
            solicitud_data,
            operadores,
        )

        if not resultado.get("exitoso"):
            return render_template(
                "crear_solicitud.html",
                error=f"Error creando solicitud: {resultado.get('error')}",
                **contexto,
            ), 400

        app_logger.info(f"Solicitud {resultado['solicitud_id']} creada exitosamente")

        return render_template(
            "confirmacion.html",
            solicitud_id=resultado["solicitud_id"],
            cantidad_usuarios=resultado["cantidad_usuarios"],
            disponibilidad=resultado.get("disponibilidad"),
        )

    except Exception as e:
        app_logger.error(f"Error en crear_solicitud: {e}")
        return render_template(
            "crear_solicitud.html",
            error=f"Error interno del sistema: {str(e)}",
            **_contexto_formulario(request.form),
        ), 500
    finally:
        try:
            if 'ruta_archivo' in locals() and ruta_archivo and os.path.exists(ruta_archivo):
                os.remove(ruta_archivo)
        except Exception:
            pass


@solicitud_bp.route("/api/disponibilidad", methods=["GET"])
@require_permission("solicitud.create")
def disponibilidad_cupos():
    """Devuelve disponibilidad de cupos para unidad y fecha."""
    try:
        unidad = request.args.get("unidad", "").strip()
        fecha_actividad = request.args.get("fecha", "").strip()
        area = request.args.get("area", "").strip() or None
        franja = request.args.get("franja", "").strip()

        if not unidad:
            return validation_error(
                field="unidad",
                message="Debe seleccionar una unidad para consultar disponibilidad",
                error_code="DISPONIBILIDAD_UNIDAD_REQUERIDA",
            )

        if not fecha_actividad:
            return validation_error(
                field="fecha",
                message="Debe seleccionar una fecha para consultar disponibilidad",
                error_code="DISPONIBILIDAD_FECHA_REQUERIDA",
            )

        if franja and "|" not in franja:
            return validation_error(
                field="franja",
                message="Formato de franja inválido. Use 'jornada|horario'",
                error_code="DISPONIBILIDAD_FRANJA_FORMATO_INVALIDO",
            )

        jornada = None
        horario = None
        if franja and "|" in franja:
            jornada, horario = franja.split("|", 1)

        if area and not jornada:
            return business_error(
                message="Para validar cupos por área debe seleccionar una franja horaria",
                error_code="DISPONIBILIDAD_REQUIERE_FRANJA_PARA_AREA",
                details={"area": area},
            )

        disponibilidad = obtener_disponibilidad_cupos(unidad, fecha_actividad, area=area, jornada=jornada, horario=horario)
        return success(disponibilidad, "Disponibilidad obtenida")
    except Exception as e:
        app_logger.error(f"Error consultando disponibilidad: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@solicitud_bp.route("/api/unidades-permitidas", methods=["GET"])
@require_permission("solicitud.create")
def unidades_permitidas():
    """Devuelve las unidades que el usuario actual puede usar para crear solicitudes."""
    try:
        from KERNEL.responses import success, error
        
        # Si es admin, tiene acceso a todas las unidades
        if session.get("auth_kind") == "admin":
            return success(
                {"all_units": True, "unidades": []},
                "El usuario admin tiene acceso a todas las unidades"
            )
        
        # Si es usuario operativo, obtener sus unidades autorizadas
        if session.get("auth_kind") == "usuario":
            usuario_id = session.get("usuario_id")
            unidades_asignadas = _get_unidades_usuario(usuario_id)
            return success(
                {"all_units": False, "unidades": unidades_asignadas},
                "Unidades del usuario obtenidas"
            )
        
        # Por defecto, no tiene acceso
        return success(
            {"all_units": False, "unidades": []},
            "Sin unidades asignadas"
        )
    except Exception as e:
        app_logger.error(f"Error obteniendo unidades permitidas: {e}")
        return error(f"Error interno del servidor: {str(e)}", status_code=500)


@solicitud_bp.route("/mis_solicitudes", methods=["GET"])
@require_any_permission(["solicitud.view", "solicitud.create"])
def mis_solicitudes():
    """Muestra las solicitudes del usuario actual"""
    try:
        usuario = session.get("usuario", {})
        return render_template("mis_solicitudes.html", usuario=usuario)
    except Exception as e:
        app_logger.error(f"Error en mis_solicitudes: {e}")
        return error(f"Error: {str(e)}"), 500


@solicitud_bp.route("/<int:solicitud_id>", methods=["GET"])
@require_any_permission(["solicitud.view", "solicitud.create"])
def ver_solicitud(solicitud_id):
    """Muestra los detalles de una solicitud"""
    try:
        from app.models.usuario_model import Solicitud, UsuarioSolicitud

        solicitud = Solicitud.get_by_id(solicitud_id)
        if not solicitud:
            return render_template("error_404.html"), 404

        usuarios = UsuarioSolicitud.get_by_solicitud_id(solicitud_id)

        return render_template(
            "detalle_solicitud.html",
            solicitud=solicitud,
            usuarios=usuarios
        )
    except Exception as e:
        app_logger.error(f"Error en ver_solicitud: {e}")
        return error(f"Error: {str(e)}"), 500
