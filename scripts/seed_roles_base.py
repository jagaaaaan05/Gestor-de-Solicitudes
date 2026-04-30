"""Siembra roles base empresariales y asigna permisos iniciales."""
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_update

SQL_STATEMENTS = [
    """
    DECLARE @mod_sol INT = (SELECT modulo_id FROM modulo WHERE codigo = 'solicitud');
    IF @mod_sol IS NOT NULL
    BEGIN
        IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_sol AND accion = 'create')
            INSERT INTO permiso (modulo_id, accion, descripcion, activo)
            VALUES (@mod_sol, 'create', 'Crear solicitudes', 1);
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM rol WHERE codigo = 'GESTOR_SOLICITUDES')
        INSERT INTO rol (codigo, nombre, activo) VALUES ('GESTOR_SOLICITUDES', 'Gestor de Solicitudes', 1);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM rol WHERE codigo = 'ADMIN_OPERATIVO')
        INSERT INTO rol (codigo, nombre, activo) VALUES ('ADMIN_OPERATIVO', 'Administrador Operativo', 1);
    """,
    """
    DECLARE @rol_gestor INT = (SELECT rol_id FROM rol WHERE codigo = 'GESTOR_SOLICITUDES');
    DECLARE @perm_sol_create INT = (
        SELECT p.permiso_id
        FROM permiso p
        INNER JOIN modulo m ON m.modulo_id = p.modulo_id
        WHERE m.codigo = 'solicitud' AND p.accion = 'create'
    );
    IF @rol_gestor IS NOT NULL AND @perm_sol_create IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM rol_permiso WHERE rol_id = @rol_gestor AND permiso_id = @perm_sol_create)
    BEGIN
        INSERT INTO rol_permiso (rol_id, permiso_id) VALUES (@rol_gestor, @perm_sol_create);
    END
    """,
    """
    DECLARE @rol_admin_op INT = (SELECT rol_id FROM rol WHERE codigo = 'ADMIN_OPERATIVO');
    IF @rol_admin_op IS NOT NULL
    BEGIN
        INSERT INTO rol_permiso (rol_id, permiso_id)
        SELECT @rol_admin_op, p.permiso_id
        FROM permiso p
        INNER JOIN modulo m ON m.modulo_id = p.modulo_id
        WHERE (
            (m.codigo = 'admin.panel' AND p.accion = 'view')
            OR (m.codigo = 'solicitud' AND p.accion IN ('create', 'view', 'edit'))
            OR (m.codigo = 'matriz' AND p.accion IN ('view', 'edit', 'publish'))
            OR (m.codigo = 'estadistica' AND p.accion = 'view')
            OR (m.codigo = 'config' AND p.accion = 'view')
        )
        AND NOT EXISTS (
            SELECT 1 FROM rol_permiso rp WHERE rp.rol_id = @rol_admin_op AND rp.permiso_id = p.permiso_id
        );
    END
    """,
]

for idx, statement in enumerate(SQL_STATEMENTS, start=1):
    print(f"[{idx}/{len(SQL_STATEMENTS)}] Aplicando seed de roles...")
    execute_update(statement)

print("Seed de roles base completado")
