"""Servicios RBAC para roles y permisos dinamicos."""
from app.database import execute_query, execute_query_single, execute_update, execute_insert_return_id


def _dict_rows(rows):
    return [dict(r) if hasattr(r, "keys") else r for r in rows]


def get_permissions_for_admin(admin_id):
    """Obtiene permisos efectivos de un administrador via admin_rol -> rol_permiso."""
    try:
        rows = execute_query(
            """
            SELECT DISTINCT m.codigo, p.accion
            FROM admin_rol ar
            INNER JOIN rol r ON r.rol_id = ar.rol_id AND r.activo = 1
            INNER JOIN rol_permiso rp ON rp.rol_id = r.rol_id
            INNER JOIN permiso p ON p.permiso_id = rp.permiso_id AND p.activo = 1
            INNER JOIN modulo m ON m.modulo_id = p.modulo_id AND m.activo = 1
            WHERE ar.admin_id = ?
            """,
            (admin_id,),
        )
    except Exception:
        return []
    permisos = []
    for row in rows:
        permisos.append(f"{row[0]}.{row[1]}")
    return sorted(set(permisos))


def get_permissions_for_user(usuario_id):
    """Obtiene permisos efectivos de un usuario via usuario_rol -> rol_permiso."""
    try:
        rows = execute_query(
            """
            SELECT DISTINCT m.codigo, p.accion
            FROM usuario_rol ur
            INNER JOIN rol r ON r.rol_id = ur.rol_id AND r.activo = 1
            INNER JOIN rol_permiso rp ON rp.rol_id = r.rol_id
            INNER JOIN permiso p ON p.permiso_id = rp.permiso_id AND p.activo = 1
            INNER JOIN modulo m ON m.modulo_id = p.modulo_id AND m.activo = 1
            WHERE ur.usuario_id = ?
            """,
            (usuario_id,),
        )
    except Exception:
        return []

    permisos = []
    for row in rows:
        permisos.append(f"{row[0]}.{row[1]}")
    return sorted(set(permisos))


def list_modulos_y_permisos():
    try:
        rows = execute_query(
            """
            SELECT m.modulo_id, m.codigo, m.nombre, p.permiso_id, p.accion, p.descripcion
            FROM modulo m
            LEFT JOIN permiso p ON p.modulo_id = m.modulo_id
            WHERE m.activo = 1
            ORDER BY m.nombre, p.accion
            """
        )
    except Exception:
        return []
    modulos = {}
    for row in rows:
        modulo_id, codigo, nombre, permiso_id, accion, descripcion = row
        if modulo_id not in modulos:
            modulos[modulo_id] = {
                "id": modulo_id,
                "codigo": codigo,
                "nombre": nombre,
                "permisos": [],
            }
        if permiso_id:
            modulos[modulo_id]["permisos"].append(
                {
                    "id": permiso_id,
                    "accion": accion,
                    "descripcion": descripcion,
                    "codigo": f"{codigo}.{accion}",
                }
            )
    return list(modulos.values())


def list_roles():
    try:
        rows = execute_query("SELECT rol_id, codigo, nombre, activo FROM rol ORDER BY nombre")
    except Exception:
        return []
    roles = []
    for row in rows:
        rol_id, codigo, nombre, activo = row
        permisos_rows = execute_query(
            """
            SELECT p.permiso_id, m.codigo, p.accion
            FROM rol_permiso rp
            INNER JOIN permiso p ON p.permiso_id = rp.permiso_id
            INNER JOIN modulo m ON m.modulo_id = p.modulo_id
            WHERE rp.rol_id = ?
            ORDER BY m.codigo, p.accion
            """,
            (rol_id,),
        )
        permisos = [
            {
                "id": pr[0],
                "codigo": f"{pr[1]}.{pr[2]}",
            }
            for pr in permisos_rows
        ]
        roles.append(
            {
                "id": rol_id,
                "codigo": codigo,
                "nombre": nombre,
                "activo": bool(activo),
                "permisos": permisos,
            }
        )
    return roles


def create_role(codigo, nombre, activo=True):
    return execute_insert_return_id(
        "INSERT INTO rol (codigo, nombre, activo) OUTPUT INSERTED.rol_id VALUES (?, ?, ?)",
        (codigo, nombre, 1 if activo else 0),
    )


def update_role(rol_id, codigo, nombre, activo=True):
    execute_update(
        "UPDATE rol SET codigo = ?, nombre = ?, activo = ? WHERE rol_id = ?",
        (codigo, nombre, 1 if activo else 0, rol_id),
    )


def delete_role(rol_id):
    execute_update("DELETE FROM rol WHERE rol_id = ?", (rol_id,))


def set_role_permissions(rol_id, permiso_ids):
    execute_update("DELETE FROM rol_permiso WHERE rol_id = ?", (rol_id,))
    for permiso_id in permiso_ids:
        execute_update(
            "INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (?, ?)",
            (rol_id, permiso_id),
        )


def list_admin_roles(admin_id):
    try:
        rows = execute_query(
            """
            SELECT r.rol_id, r.nombre, r.codigo
            FROM admin_rol ar
            INNER JOIN rol r ON r.rol_id = ar.rol_id
            WHERE ar.admin_id = ?
            ORDER BY r.nombre
            """,
            (admin_id,),
        )
    except Exception:
        return []
    return [{"id": r[0], "nombre": r[1], "codigo": r[2]} for r in rows]


def list_user_roles(usuario_id):
    """Lista roles asignados a un usuario de negocio."""
    try:
        rows = execute_query(
            """
            SELECT r.rol_id, r.nombre, r.codigo
            FROM usuario_rol ur
            INNER JOIN rol r ON r.rol_id = ur.rol_id
            WHERE ur.usuario_id = ?
            ORDER BY r.nombre
            """,
            (usuario_id,),
        )
    except Exception:
        return []
    return [{"id": r[0], "nombre": r[1], "codigo": r[2]} for r in rows]


def set_admin_roles(admin_id, role_ids):
    execute_update("DELETE FROM admin_rol WHERE admin_id = ?", (admin_id,))
    for role_id in role_ids:
        execute_update(
            "INSERT INTO admin_rol (admin_id, rol_id) VALUES (?, ?)",
            (admin_id, role_id),
        )


def set_user_roles(usuario_id, role_ids):
    """Asigna roles a un usuario de negocio en usuario_rol."""
    execute_update("DELETE FROM usuario_rol WHERE usuario_id = ?", (usuario_id,))
    for role_id in role_ids:
        execute_update(
            "INSERT INTO usuario_rol (usuario_id, rol_id) VALUES (?, ?)",
            (usuario_id, role_id),
        )


def get_permission_id_by_code(permission_code):
    if "." not in permission_code:
        return None
    modulo, accion = permission_code.split(".", 1)
    row = execute_query_single(
        """
        SELECT p.permiso_id
        FROM permiso p
        INNER JOIN modulo m ON m.modulo_id = p.modulo_id
        WHERE m.codigo = ? AND p.accion = ?
        """,
        (modulo, accion),
    )
    return row[0] if row else None
