"""
Servicio de autenticación
Gestiona login y manejo de sesiones de administradores
"""
from app.models.usuario_model import Administrador
from app.database import execute_query_single
from KERNEL.security import verify_password
from KERNEL.logger import auth_logger
from app.services.rbac_service import (
    get_permissions_for_admin,
    list_admin_roles,
    get_permissions_for_user,
    list_user_roles,
)

def login_admin(username, password):
    """
    Autentica un administrador
    
    Args:
        username: Nombre de usuario o email del administrador
        password: Contraseña en texto plano
        
    Returns:
        Dictionary con datos del admin si es válido, None si no
    """
    try:
        admin = Administrador.get_by_username_or_email(username)
        
        if not admin:
            auth_logger.warning(f"Intento de login con usuario inexistente: {username}")
            return None
        
        if not admin.get("activo"):
            auth_logger.warning(f"Intento de login con usuario inactivo: {username}")
            return None
        
        if verify_password(password, admin["password_hash"]):
            Administrador.update_last_login(admin["id"])
            auth_logger.info(f"Login exitoso: {username}")
            return admin
        
        auth_logger.warning(f"Intento de login con contraseña incorrecta: {username}")
        return None
    
    except Exception as e:
        auth_logger.error(f"Error en login: {e}")
        raise

def get_admin_info(admin_id):
    """
    Obtiene información de un administrador
    
    Args:
        admin_id: ID del administrador
        
    Returns:
        Dictionary con datos del administrador
    """
    try:
        admin = Administrador.get_by_id(admin_id)
        if not admin:
            auth_logger.warning(f"Administrador no encontrado: {admin_id}")
        return admin
    except Exception as e:
        auth_logger.error(f"Error obteniendo info de admin: {e}")
        raise


def login_usuario(identifier, password):
    """
    Autentica un usuario de la tabla usuario por email o nombre+apellido.
    
    Args:
        identifier: Email o "nombre apellido" del usuario
        password: Contraseña en texto plano
        
    Returns:
        Dictionary con datos del usuario si es válido, None si no
    """
    try:
        # Primero intenta búsqueda exacta por email
        row = execute_query_single(
            """
            SELECT usuario_id, email, nombre, apellido, password_hash, activo
            FROM usuario
            WHERE email = ?
            """,
            (identifier,),
        )
        
        # Si no encuentra por email, intenta buscar por nombre+apellido
        if not row:
            row = execute_query_single(
                """
                SELECT usuario_id, email, nombre, apellido, password_hash, activo
                FROM usuario
                WHERE (nombre + ' ' + apellido) = ? OR (apellido + ' ' + nombre) = ?
                """,
                (identifier, identifier),
            )

        if not row:
            return None

        if not row[5]:
            auth_logger.warning(f"Intento de login usuario inactivo: {identifier}")
            return None

        if not verify_password(password, row[4]):
            auth_logger.warning(f"Intento de login usuario con password invalida: {identifier}")
            return None

        return {
            "id": row[0],
            "email": row[1],
            "nombre": row[2],
            "apellido": row[3],
        }
    except Exception as e:
        auth_logger.error(f"Error en login de usuario: {e}")
        raise


def build_admin_auth_payload(admin):
    """Construye payload de sesion para administrador con roles/permisos dinamicos."""
    roles = list_admin_roles(admin["id"])
    permissions = get_permissions_for_admin(admin["id"])
    if not permissions:
        # Compatibilidad con instalacion existente: admin sin roles conservan acceso completo.
        permissions = ["*"]

    return {
        "kind": "admin",
        "id": admin["id"],
        "display": admin.get("usuario", "Administrador"),
        "roles": roles,
        "permissions": permissions,
    }


def build_user_auth_payload(user):
    """Construye payload de sesion para usuario con roles/permisos dinamicos."""
    roles = list_user_roles(user["id"])
    permissions = get_permissions_for_user(user["id"])

    return {
        "kind": "usuario",
        "id": user["id"],
        "display": user.get("nombre", "Usuario"),
        "roles": roles,
        "permissions": permissions,
    }