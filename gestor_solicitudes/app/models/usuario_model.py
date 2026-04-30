"""
Modelo para usuarios administrativos
Gestiona consultas relacionadas con administradores
"""
from app.database import execute_query, execute_query_single, execute_insert_return_id
from KERNEL.logger import db_logger

class Administrador:
    """Modelo para administradores del sistema"""
    
    @staticmethod
    def get_by_username(username):
        """
        Obtiene un administrador por nombre de usuario
        
        Args:
            username: Nombre de usuario
            
        Returns:
            Dictionary con datos del administrador o None
        """
        try:
            query = """
            SELECT id, usuario, password_hash, email, activo, ultimo_login
            FROM administradores
            WHERE usuario = ?
            """
            result = execute_query_single(query, (username,))
            
            if result:
                return {
                    "id": result[0],
                    "usuario": result[1],
                    "password_hash": result[2],
                    "email": result[3],
                    "activo": result[4],
                    "ultimo_login": result[5]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo administrador: {e}")
            raise
    
    @staticmethod
    def get_by_username_or_email(identifier):
        """
        Obtiene un administrador por nombre de usuario o email
        Intenta buscar primero por usuario, luego por email
        
        Args:
            identifier: Nombre de usuario o email
            
        Returns:
            Dictionary con datos del administrador o None
        """
        try:
            query = """
            SELECT id, usuario, password_hash, email, activo, ultimo_login
            FROM administradores
            WHERE usuario = ? OR email = ?
            """
            result = execute_query_single(query, (identifier, identifier))
            
            if result:
                return {
                    "id": result[0],
                    "usuario": result[1],
                    "password_hash": result[2],
                    "email": result[3],
                    "activo": result[4],
                    "ultimo_login": result[5]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo administrador: {e}")
            raise
    
    @staticmethod
    def get_by_id(admin_id):
        """
        Obtiene un administrador por ID
        
        Args:
            admin_id: ID del administrador
            
        Returns:
            Dictionary con datos del administrador o None
        """
        try:
            query = """
            SELECT id, usuario, email, activo, ultimo_login
            FROM administradores
            WHERE id = ?
            """
            result = execute_query_single(query, (admin_id,))
            
            if result:
                return {
                    "id": result[0],
                    "usuario": result[1],
                    "email": result[2],
                    "activo": result[3],
                    "ultimo_login": result[4]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo administrador: {e}")
            raise
    
    @staticmethod
    def create(username, password_hash, email=None):
        """
        Crea un nuevo administrador
        
        Args:
            username: Nombre de usuario
            password_hash: Hash de la contraseña
            email: Email del administrador
            
        Returns:
            ID del administrador creado
        """
        try:
            query = """
            INSERT INTO administradores (usuario, password_hash, email)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?)
            """
            admin_id = execute_insert_return_id(query, (username, password_hash, email))
            db_logger.info(f"Administrador creado: {username}")
            return admin_id
        except Exception as e:
            db_logger.error(f"Error creando administrador: {e}")
            raise
    
    @staticmethod
    def update_last_login(admin_id):
        """
        Actualiza el último login de un administrador
        
        Args:
            admin_id: ID del administrador
        """
        try:
            query = """
            UPDATE administradores
            SET ultimo_login = GETDATE()
            WHERE id = ?
            """
            from app.database import execute_update
            execute_update(query, (admin_id,))
        except Exception as e:
            db_logger.error(f"Error actualizando último login: {e}")

class Solicitud:
    """Modelo para solicitudes"""
    
    @staticmethod
    def get_all():
        """
        Obtiene todas las solicitudes
        
        Returns:
            Lista de solicitudes
        """
        try:
            query = """
            SELECT s.solicitud_id, uf.nombre, s.fecha, s.created_at, u.nombre, 
                   s.cupos_solicitados, s.estado, a.nombre, act.nombre, 
                   l.nombre, fh.label, CONCAT(fh.hora_inicio, '-', fh.hora_fin)
            FROM solicitudes s
            LEFT JOIN unidad_funcional uf ON s.unidad_id = uf.unidad_id
            LEFT JOIN usuario u ON s.created_by_usuario_id = u.usuario_id
            LEFT JOIN area a ON s.area_id = a.area_id
            LEFT JOIN actividad act ON s.actividad_id = act.actividad_id
            LEFT JOIN lugar l ON s.lugar_id = l.lugar_id
            LEFT JOIN franja_horaria fh ON s.franja_id = fh.franja_id
            ORDER BY s.fecha DESC
            """
            rows = execute_query(query)
            
            solicitudes = []
            for row in rows:
                solicitudes.append({
                    "id": row[0],
                    "unidad": row[1],
                    "fecha": row[2],
                    "fecha_actividad": row[2],
                    "fecha_registro": row[3],
                    "usuario_creador": row[4],
                    "cantidad_usuarios": row[5],
                    "estado": row[6],
                    "area": row[7],
                    "actividad": row[8],
                    "lugar": row[9],
                    "jornada": row[10],
                    "horario": row[11]
                })
            return solicitudes
        except Exception as e:
            db_logger.error(f"Error obteniendo solicitudes: {e}")
            raise
    
    @staticmethod
    def get_by_id(solicitud_id):
        """
        Obtiene una solicitud por ID
        
        Args:
            solicitud_id: ID de la solicitud
            
        Returns:
            Dictionary con datos de la solicitud
        """
        try:
            query = """
            SELECT s.solicitud_id, uf.nombre, s.fecha, s.created_at, u.nombre, 
                   s.cupos_solicitados, s.estado, a.nombre, act.nombre, 
                   l.nombre, fh.label, CONCAT(fh.hora_inicio, '-', fh.hora_fin)
            FROM solicitudes s
            LEFT JOIN unidad_funcional uf ON s.unidad_id = uf.unidad_id
            LEFT JOIN usuario u ON s.created_by_usuario_id = u.usuario_id
            LEFT JOIN area a ON s.area_id = a.area_id
            LEFT JOIN actividad act ON s.actividad_id = act.actividad_id
            LEFT JOIN lugar l ON s.lugar_id = l.lugar_id
            LEFT JOIN franja_horaria fh ON s.franja_id = fh.franja_id
            WHERE s.solicitud_id = ?
            """
            result = execute_query_single(query, (solicitud_id,))
            
            if result:
                return {
                    "id": result[0],
                    "unidad": result[1],
                    "fecha": result[2],
                    "fecha_actividad": result[2],
                    "fecha_registro": result[3],
                    "usuario_creador": result[4],
                    "cantidad_usuarios": result[5],
                    "estado": result[6],
                    "area": result[7],
                    "actividad": result[8],
                    "lugar": result[9],
                    "jornada": result[10],
                    "horario": result[11]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo solicitud: {e}")
            raise
    
    @staticmethod
    def get_by_unidad(unidad):
        """
        Obtiene solicitudes por unidad
        
        Args:
            unidad: Nombre de la unidad
            
        Returns:
            Lista de solicitudes
        """
        try:
            query = """
            SELECT s.solicitud_id, uf.nombre, s.fecha, s.created_at, u.nombre, 
                   s.cupos_solicitados, s.estado
            FROM solicitudes s
            LEFT JOIN unidad_funcional uf ON s.unidad_id = uf.unidad_id
            LEFT JOIN usuario u ON s.created_by_usuario_id = u.usuario_id
            WHERE uf.nombre = ?
            ORDER BY s.fecha DESC
            """
            rows = execute_query(query, (unidad,))
            
            solicitudes = []
            for row in rows:
                solicitudes.append({
                    "id": row[0],
                    "unidad": row[1],
                    "fecha": row[2],
                    "fecha_actividad": row[2],
                    "fecha_registro": row[3],
                    "usuario_creador": row[4],
                    "cantidad_usuarios": row[5],
                    "estado": row[6]
                })
            return solicitudes
        except Exception as e:
            db_logger.error(f"Error obteniendo solicitudes: {e}")
            raise
    
    @staticmethod
    def create(unidad, fecha_actividad, usuario_creador, cantidad_usuarios, area, actividad, lugar, jornada, horario, tipo_solicitud='GENERAL'):
        """
        Crea una nueva solicitud
        
        Args:
            unidad: Unidad solicitante
            fecha_actividad: Fecha en la que se requiere el cupo (YYYY-MM-DD)
            usuario_creador: Usuario que crea la solicitud
            cantidad_usuarios: Cantidad de usuarios en la solicitud
            area: Área o departamento
            actividad: Tipo de actividad
            lugar: Lugar de realización
            jornada: Jornada (Mañana/Tarde/Noche)
            horario: Horario específico
            tipo_solicitud: Tipo de solicitud (default 'GENERAL')
            
        Returns:
            ID de la solicitud creada
        """
        try:
            # Obtener IDs de las referencias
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

            # CONCAT de campos TIME en SQL Server produce HH:MM:SS.NNNNNNN, no HH:MM.
            # Usamos LEFT(CONVERT(...,108),5) para obtener solo HH:MM.
            hora_i, hora_f = (horario.split("-", 1) + [""])[:2]
            _franja_row = execute_query_single(
                """SELECT franja_id FROM franja_horaria
                   WHERE label = ?
                     AND LEFT(CONVERT(varchar, hora_inicio, 108), 5) = ?
                     AND LEFT(CONVERT(varchar, hora_fin,    108), 5) = ?""",
                (jornada, hora_i.strip(), hora_f.strip()),
            )
            if not _franja_row:
                raise ValueError(f"Franja no encontrada: label='{jornada}' horario='{horario}'")
            franja_id = _franja_row[0]

            usuario_row = execute_query_single("SELECT usuario_id FROM usuario WHERE nombre = ?", (usuario_creador,))
            usuario_id = usuario_row[0] if usuario_row else None
            
            query = """
            INSERT INTO solicitudes 
            (unidad_id, fecha, franja_id, area_id, actividad_id, lugar_id, tipo_solicitud, cupos_solicitados, created_by_usuario_id)
            OUTPUT INSERTED.solicitud_id
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            solicitud_id = execute_insert_return_id(
                query,
                (unidad_id, fecha_actividad, franja_id, area_id, actividad_id, lugar_id, tipo_solicitud, cantidad_usuarios, usuario_id)
            )
            db_logger.info(f"Solicitud creada: {solicitud_id}")
            return solicitud_id
        except Exception as e:
            db_logger.error(f"Error creando solicitud: {e}")
            raise
    
    @staticmethod
    def update_estado(solicitud_id, nuevo_estado):
        """
        Actualiza el estado de una solicitud con validación de máquina de estados.
        
        Args:
            solicitud_id: ID de la solicitud
            nuevo_estado: Nuevo estado
            
        Raises:
            ValueError: Si la transición es inválida
        """
        from app.services.estado_service import puede_transicionar
        
        try:
            # Obtener estado actual
            estado_actual_row = execute_query_single(
                "SELECT estado FROM solicitudes WHERE solicitud_id = ?",
                (solicitud_id,)
            )
            if not estado_actual_row:
                raise ValueError(f"Solicitud {solicitud_id} no encontrada")
            
            estado_actual = estado_actual_row[0]
            
            # Validar transición
            es_valida, razon = puede_transicionar(estado_actual, nuevo_estado)
            if not es_valida:
                raise ValueError(f"Cambio de estado inválido: {razon}")
            
            # Actualizar estado
            from app.database import execute_update
            query = """
            UPDATE solicitudes
            SET estado = ?
            WHERE solicitud_id = ?
            """
            execute_update(query, (nuevo_estado, solicitud_id))
            db_logger.info(f"Solicitud {solicitud_id} estado: {estado_actual} → {nuevo_estado}")
        except Exception as e:
            db_logger.error(f"Error actualizando solicitud: {e}")
            raise

class UsuarioSolicitud:
    """Modelo para usuarios asociados a solicitudes"""
    
    @staticmethod
    def get_by_solicitud_id(solicitud_id):
        """
        Obtiene usuarios de una solicitud
        
        Args:
            solicitud_id: ID de la solicitud
            
        Returns:
            Lista de usuarios
        """
        try:
            query = """
            SELECT id, nombre, documento, correo, cedula, unidad, codigo_operador
            FROM usuarios_solicitud
            WHERE solicitud_id = ?
            """
            rows = execute_query(query, (solicitud_id,))
            
            usuarios = []
            for row in rows:
                usuarios.append({
                    "id": row[0],
                    "nombre": row[1],
                    "documento": row[2],
                    "correo": row[3],
                    "cedula": row[4],
                    "unidad": row[5],
                    "codigo_operador": row[6],
                })
            return usuarios
        except Exception as e:
            db_logger.error(f"Error obteniendo usuarios: {e}")
            raise
    
    @staticmethod
    def create(solicitud_id, nombre, documento, correo, cedula=None, unidad=None, codigo_operador=None):
        """
        Crea un usuario para una solicitud
        
        Args:
            solicitud_id: ID de la solicitud
            nombre: Nombre del usuario
            documento: Documento de identidad
            correo: Correo electrónico
            cedula: Cédula (opcional)
            unidad: Unidad (opcional)
            
        Returns:
            ID del usuario creado
        """
        try:
            query = """
            INSERT INTO usuarios_solicitud 
            (solicitud_id, nombre, documento, correo, cedula, unidad, codigo_operador)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            usuario_id = execute_insert_return_id(
                query,
                (solicitud_id, nombre, documento, correo, cedula, unidad, codigo_operador)
            )
            return usuario_id
        except Exception as e:
            db_logger.error(f"Error creando usuario de solicitud: {e}")
            raise

class Cupo:
    """Modelo para gestión de cupos por unidad"""
    
    @staticmethod
    def get_all():
        """
        Obtiene todos los cupos
        
        Returns:
            Lista de cupos
        """
        try:
            query = """
            SELECT id, unidad, cupos_disponibles, cupos_usados
            FROM cupos
            ORDER BY unidad
            """
            rows = execute_query(query)
            
            cupos = []
            for row in rows:
                cupos.append({
                    "id": row[0],
                    "unidad": row[1],
                    "cupos_disponibles": row[2],
                    "cupos_usados": row[3]
                })
            return cupos
        except Exception as e:
            db_logger.error(f"Error obteniendo cupos: {e}")
            raise
    
    @staticmethod
    def get_by_unidad(unidad):
        """
        Obtiene cupos de una unidad
        
        Args:
            unidad: Nombre de la unidad
            
        Returns:
            Dictionary con datos de cupos
        """
        try:
            query = """
            SELECT id, unidad, cupos_disponibles, cupos_usados
            FROM cupos
            WHERE unidad = ?
            """
            result = execute_query_single(query, (unidad,))
            
            if result:
                return {
                    "id": result[0],
                    "unidad": result[1],
                    "cupos_disponibles": result[2],
                    "cupos_usados": result[3]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo cupo: {e}")
            raise
    
    @staticmethod
    def create(unidad, cupos_disponibles):
        """
        Crea cupos para una unidad
        
        Args:
            unidad: Nombre de la unidad
            cupos_disponibles: Cantidad de cupos disponibles
            
        Returns:
            ID del cupo creado
        """
        try:
            query = """
            INSERT INTO cupos (unidad, cupos_disponibles)
            OUTPUT INSERTED.id
            VALUES (?, ?)
            """
            cupo_id = execute_insert_return_id(query, (unidad, cupos_disponibles))
            db_logger.info(f"Cupos creados para unidad: {unidad}")
            return cupo_id
        except Exception as e:
            db_logger.error(f"Error creando cupos: {e}")
            raise
    
    @staticmethod
    def update_cupos(unidad, cupos_disponibles):
        """
        Actualiza cupos disponibles de una unidad
        
        Args:
            unidad: Nombre de la unidad
            cupos_disponibles: Nueva cantidad de cupos
        """
        try:
            from app.database import execute_update
            query = """
            UPDATE cupos
            SET cupos_disponibles = ?, fecha_actualizacion = GETDATE()
            WHERE unidad = ?
            """
            execute_update(query, (cupos_disponibles, unidad))
            db_logger.info(f"Cupos actualizados para unidad: {unidad}")
        except Exception as e:
            db_logger.error(f"Error actualizando cupos: {e}")
            raise

    @staticmethod
    def usar_cupos(unidad, cantidad):
        """""
        Reserva cupos para una unidad (disminuye cupos_disponibles y aumenta cupos_usados).

        Args:
            unidad: Nombre de la unidad
            cantidad: Cantidad de cupos a usar

        Returns:
            True si se pudo reservar, False si no hay cupos suficientes
        """
        try:
            from app.database import execute_update, execute_query_single

            # Verificar cuántos cupos hay disponibles
            query_select = """
            SELECT cupos_disponibles, cupos_usados
            FROM cupos
            WHERE unidad = ?
            """
            result = execute_query_single(query_select, (unidad,))
            if not result:
                db_logger.warning(f"Unidad no encontrada al reservar cupos: {unidad}")
                return False

            disponibles, usados = result[0], result[1]
            if disponibles is None:
                disponibles = 0
            if usados is None:
                usados = 0

            if cantidad > disponibles:
                db_logger.warning(f"No hay cupos suficientes para unidad {unidad}: disponibles={disponibles}, requeridos={cantidad}")
                return False

            nuevos_disponibles = disponibles - cantidad
            nuevos_usados = usados + cantidad

            query_update = """
            UPDATE cupos
            SET cupos_disponibles = ?, cupos_usados = ?, fecha_actualizacion = GETDATE()
            WHERE unidad = ?
            """
            execute_update(query_update, (nuevos_disponibles, nuevos_usados, unidad))
            db_logger.info(f"Reservados {cantidad} cupos para unidad {unidad}")
            return True
        except Exception as e:
            db_logger.error(f"Error reservando cupos: {e}")
            raise


class CupoDiario:
    """Modelo para gestión de cupos por unidad y fecha específica"""

    @staticmethod
    def get_all(limit_days=14):
        """Obtiene los cupos diarios próximos (por defecto, 14 días)."""
        try:
            query = """
            SELECT cd.cupo_diario_id, uf.nombre, cd.fecha, cd.cupos_disponibles, a.nombre, act.nombre
            FROM cupos_diarios cd
            LEFT JOIN unidad_funcional uf ON cd.unidad_id = uf.unidad_id
            LEFT JOIN area a ON cd.area_id = a.area_id
            LEFT JOIN actividad act ON cd.actividad_id = act.actividad_id
            WHERE cd.fecha >= CONVERT(date, GETDATE())
            ORDER BY cd.fecha, uf.nombre
            """
            rows = execute_query(query)

            cupos = []
            for row in rows:
                cupos.append({
                    "id": row[0],
                    "unidad": row[1],
                    "fecha": row[2].isoformat() if row[2] else None,
                    "cupos_disponibles": row[3],
                    "area": row[4],
                    "actividad": row[5]
                })
            return cupos
        except Exception as e:
            db_logger.error(f"Error obteniendo cupos diarios: {e}")
            raise

    @staticmethod
    def get_by_unidad_y_fecha(unidad, fecha):
        """Obtiene el cupo diario para una unidad en una fecha específica."""
        try:
            query = """
            SELECT cd.cupo_diario_id, uf.nombre, cd.fecha, cd.cupos_disponibles, a.nombre, act.nombre
            FROM cupos_diarios cd
            LEFT JOIN unidad_funcional uf ON cd.unidad_id = uf.unidad_id
            LEFT JOIN area a ON cd.area_id = a.area_id
            LEFT JOIN actividad act ON cd.actividad_id = act.actividad_id
            WHERE uf.nombre = ? AND cd.fecha = ?
            """
            result = execute_query_single(query, (unidad, fecha))
            if result:
                return {
                    "id": result[0],
                    "unidad": result[1],
                    "fecha": result[2].isoformat() if result[2] else None,
                    "cupos_disponibles": result[3],
                    "area": result[4],
                    "actividad": result[5]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo cupo diario: {e}")
            raise

    @staticmethod
    def get_by_id(cupo_diario_id):
        """Obtiene un cupo diario por ID."""
        try:
            query = """
            SELECT cd.cupo_diario_id, uf.nombre, cd.fecha, cd.cupos_disponibles, a.nombre, act.nombre
            FROM cupos_diarios cd
            LEFT JOIN unidad_funcional uf ON cd.unidad_id = uf.unidad_id
            LEFT JOIN area a ON cd.area_id = a.area_id
            LEFT JOIN actividad act ON cd.actividad_id = act.actividad_id
            WHERE cd.cupo_diario_id = ?
            """
            result = execute_query_single(query, (cupo_diario_id,))
            if result:
                return {
                    "id": result[0],
                    "unidad": result[1],
                    "fecha": result[2].isoformat() if result[2] else None,
                    "cupos_disponibles": result[3],
                    "area": result[4],
                    "actividad": result[5]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo cupo diario por ID: {e}")
            raise

    @staticmethod
    def create_or_update(unidad, fecha, cupos_disponibles, area=None, actividad=None):
        """Crea o actualiza el cupo diario para una unidad, fecha, area y actividad."""
        try:
            # Obtener IDs
            unidad_id = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE nombre = ?", (unidad,))[0]
            if area:
                area_id = execute_query_single("SELECT area_id FROM area WHERE nombre = ?", (area,))[0]
            else:
                area_id = execute_query_single("SELECT MIN(area_id) FROM area")[0]  # Get first available
            if actividad:
                actividad_id = execute_query_single("SELECT actividad_id FROM actividad WHERE nombre = ?", (actividad,))[0]
            else:
                actividad_id = execute_query_single("SELECT MIN(actividad_id) FROM actividad")[0]  # Get first available

            from app.database import execute_update

            query = """
            IF EXISTS (SELECT 1 FROM cupos_diarios WHERE unidad_id = ? AND fecha = ? AND area_id = ? AND actividad_id = ?)
                UPDATE cupos_diarios
                SET cupos_disponibles = ?
                WHERE unidad_id = ? AND fecha = ? AND area_id = ? AND actividad_id = ?
            ELSE
                INSERT INTO cupos_diarios (unidad_id, fecha, area_id, actividad_id, cupos_disponibles)
                VALUES (?, ?, ?, ?, ?)
            """
            execute_update(
                query,
                (unidad_id, fecha, area_id, actividad_id, cupos_disponibles, unidad_id, fecha, area_id, actividad_id, unidad_id, fecha, area_id, actividad_id, cupos_disponibles)
            )
        except Exception as e:
            db_logger.error(f"Error creando/actualizando cupo diario: {e}")
            raise

    @staticmethod
    def usar_cupos(unidad, fecha, cantidad):
        """Reserva cupos para una unidad en una fecha específica."""
        try:
            from app.database import execute_update, execute_query_single

            # Obtener IDs
            unidad_id = execute_query_single("SELECT unidad_id FROM unidad_funcional WHERE nombre = ?", (unidad,))[0]

            query_select = """
            SELECT cupos_disponibles
            FROM cupos_diarios
            WHERE unidad_id = ? AND fecha = ?
            """
            result = execute_query_single(query_select, (unidad_id, fecha))
            if not result:
                db_logger.warning(f"No hay cupos diarios configurados para {unidad} en {fecha}")
                return False

            disponibles = result[0]
            if disponibles is None:
                disponibles = 0

            if cantidad > disponibles:
                db_logger.warning(
                    f"No hay cupos suficientes para unidad {unidad} en fecha {fecha}: disponibles={disponibles}, requeridos={cantidad}"
                )
                return False

            nuevos_disponibles = disponibles - cantidad

            query_update = """
            UPDATE cupos_diarios
            SET cupos_disponibles = ?
            WHERE unidad_id = ? AND fecha = ?
            """
            execute_update(query_update, (nuevos_disponibles, unidad_id, fecha))
            db_logger.info(f"Reservados {cantidad} cupos para unidad {unidad} en fecha {fecha}")
            return True
        except Exception as e:
            db_logger.error(f"Error reservando cupos diarios: {e}")
            raise


class UnidadFuncional:
    """Modelo para gestión de unidades funcionales"""

    @staticmethod
    def _normalizar_codigo(texto):
        """Genera un código corto en mayúsculas a partir de un texto."""
        base = "".join(ch for ch in (texto or "") if ch.isalnum() or ch.isspace()).strip().upper()
        if not base:
            base = "UNIDAD"

        partes = [p for p in base.split() if p]
        if len(partes) >= 2:
            codigo = "".join(p[0] for p in partes[:3])
        else:
            codigo = base.replace(" ", "")[:4]

        return codigo[:8] if codigo else "UNID"

    @staticmethod
    def _codigo_disponible(codigo_base, unidad_id_excluir=None):
        """Asegura que el código sea único en unidad_funcional."""
        codigo = codigo_base
        secuencia = 1

        while True:
            if unidad_id_excluir is None:
                row = execute_query_single(
                    "SELECT COUNT(1) FROM unidad_funcional WHERE codigo = ?",
                    (codigo,)
                )
            else:
                row = execute_query_single(
                    "SELECT COUNT(1) FROM unidad_funcional WHERE codigo = ? AND unidad_id <> ?",
                    (codigo, unidad_id_excluir)
                )

            existe = row[0] if row else 0
            if not existe:
                return codigo

            secuencia += 1
            sufijo = str(secuencia)
            codigo = f"{codigo_base[:max(1, 8-len(sufijo))]}{sufijo}"
    
    @staticmethod
    def get_all():
        """
        Obtiene todas las unidades funcionales
        
        Returns:
            Lista de unidades
        """
        try:
            query = """
            SELECT unidad_id, nombre, codigo, activo
            FROM unidad_funcional
            ORDER BY nombre
            """
            rows = execute_query(query)
            
            unidades = []
            for row in rows:
                unidades.append({
                    "id": row[0],
                    "nombre": row[1],
                    "descripcion": row[2],
                    "codigo": row[2],
                    "activo": row[3]
                })
            return unidades
        except Exception as e:
            db_logger.error(f"Error obteniendo unidades: {e}")
            raise
    
    @staticmethod
    def get_by_id(unidad_id):
        """
        Obtiene una unidad por ID
        
        Args:
            unidad_id: ID de la unidad
            
        Returns:
            Dictionary con datos de la unidad
        """
        try:
            query = """
            SELECT unidad_id, nombre, codigo, activo
            FROM unidad_funcional
            WHERE unidad_id = ?
            """
            result = execute_query_single(query, (unidad_id,))
            
            if result:
                return {
                    "id": result[0],
                    "nombre": result[1],
                    "descripcion": result[2],
                    "codigo": result[2],
                    "activo": result[3]
                }
            return None
        except Exception as e:
            db_logger.error(f"Error obteniendo unidad: {e}")
            raise
    
    @staticmethod
    def create(nombre, descripcion=None):
        """
        Crea una nueva unidad funcional
        
        Args:
            nombre: Nombre de la unidad
            descripcion: Descripción opcional
            
        Returns:
            ID de la unidad creada
        """
        try:
            codigo_fuente = descripcion if descripcion else nombre
            codigo_base = UnidadFuncional._normalizar_codigo(codigo_fuente)
            codigo = UnidadFuncional._codigo_disponible(codigo_base)

            query = """
            INSERT INTO unidad_funcional (codigo, nombre)
            OUTPUT INSERTED.unidad_id
            VALUES (?, ?)
            """
            unidad_id = execute_insert_return_id(query, (codigo, nombre))
            db_logger.info(f"Unidad creada: {nombre}")
            return unidad_id
        except Exception as e:
            db_logger.error(f"Error creando unidad: {e}")
            raise
    
    @staticmethod
    def update(unidad_id, nombre, descripcion=None):
        """
        Actualiza una unidad funcional
        
        Args:
            unidad_id: ID de la unidad
            nombre: Nuevo nombre
            descripcion: Nueva descripción
        """
        try:
            from app.database import execute_update

            unidad_actual = UnidadFuncional.get_by_id(unidad_id)
            if not unidad_actual:
                return

            if descripcion:
                codigo_base = UnidadFuncional._normalizar_codigo(descripcion)
                codigo_nuevo = UnidadFuncional._codigo_disponible(codigo_base, unidad_id_excluir=unidad_id)
            else:
                codigo_nuevo = unidad_actual.get("codigo")

            query = """
            UPDATE unidad_funcional
            SET nombre = ?, codigo = ?
            WHERE unidad_id = ?
            """
            execute_update(query, (nombre, codigo_nuevo, unidad_id))
            db_logger.info(f"Unidad actualizada: {unidad_id}")
        except Exception as e:
            db_logger.error(f"Error actualizando unidad: {e}")
            raise
    
    @staticmethod
    def delete(unidad_id):
        """
        Elimina una unidad funcional
        
        Args:
            unidad_id: ID de la unidad
        """
        try:
            from app.database import execute_update
            query = """
            DELETE FROM unidad_funcional
            WHERE unidad_id = ?
            """
            execute_update(query, (unidad_id,))
            db_logger.info(f"Unidad eliminada: {unidad_id}")
        except Exception as e:
            db_logger.error(f"Error eliminando unidad: {e}")
            raise
