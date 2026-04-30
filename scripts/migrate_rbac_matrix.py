"""Migracion incremental para RBAC dinamico, usuarios_solicitud y matriz de cupos."""
import sys
sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_update

SQL_STATEMENTS = [
    """
    IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[usuarios_solicitud]') AND type = N'U')
    BEGIN
        CREATE TABLE [dbo].[usuarios_solicitud](
            [id] INT IDENTITY(1,1) NOT NULL,
            [solicitud_id] INT NOT NULL,
            [nombre] NVARCHAR(200) NOT NULL,
            [documento] NVARCHAR(50) NOT NULL,
            [correo] NVARCHAR(200) NOT NULL,
            [cedula] NVARCHAR(50) NULL,
            [unidad] NVARCHAR(200) NULL,
            [codigo_operador] NVARCHAR(50) NULL,
            [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_us_created] DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT [PK_usuarios_solicitud] PRIMARY KEY CLUSTERED ([id] ASC)
        );

        ALTER TABLE [dbo].[usuarios_solicitud]
            ADD CONSTRAINT [FK_us_solicitud] FOREIGN KEY([solicitud_id]) REFERENCES [dbo].[solicitudes]([solicitud_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    END
    """,
    """
    IF COL_LENGTH('dbo.usuarios_solicitud', 'codigo_operador') IS NULL
    BEGIN
        ALTER TABLE [dbo].[usuarios_solicitud] ADD [codigo_operador] NVARCHAR(50) NULL;
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[admin_rol]') AND type = N'U')
    BEGIN
        CREATE TABLE [dbo].[admin_rol](
            [admin_id] INT NOT NULL,
            [rol_id] INT NOT NULL,
        CONSTRAINT [PK_admin_rol] PRIMARY KEY CLUSTERED ([admin_id] ASC, [rol_id] ASC)
        );

        ALTER TABLE [dbo].[admin_rol]
            ADD CONSTRAINT [FK_ar_admin] FOREIGN KEY([admin_id]) REFERENCES [dbo].[administradores]([id]) ON UPDATE CASCADE ON DELETE CASCADE;
        ALTER TABLE [dbo].[admin_rol]
            ADD CONSTRAINT [FK_ar_rol] FOREIGN KEY([rol_id]) REFERENCES [dbo].[rol]([rol_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[matriz_cupos_publicacion]') AND type = N'U')
    BEGIN
        CREATE TABLE [dbo].[matriz_cupos_publicacion](
            [matriz_id] INT IDENTITY(1,1) NOT NULL,
            [unidad_id] INT NOT NULL,
            [semana_inicio] DATE NOT NULL,
            [estado] NVARCHAR(20) NOT NULL CONSTRAINT [DF_matriz_estado] DEFAULT ('BORRADOR'),
            [publicado] BIT NOT NULL CONSTRAINT [DF_matriz_publicado] DEFAULT ((0)),
            [publicado_at] DATETIME2(0) NULL,
            [created_by_admin_id] INT NULL,
            [published_by_admin_id] INT NULL,
            [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_matriz_created] DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT [PK_matriz_pub] PRIMARY KEY CLUSTERED ([matriz_id] ASC)
        );

        CREATE NONCLUSTERED INDEX [IX_matriz_unidad_semana] ON [dbo].[matriz_cupos_publicacion]([unidad_id],[semana_inicio],[estado]);

        ALTER TABLE [dbo].[matriz_cupos_publicacion]
            ADD CONSTRAINT [FK_matriz_unidad] FOREIGN KEY([unidad_id]) REFERENCES [dbo].[unidad_funcional]([unidad_id]) ON UPDATE CASCADE ON DELETE NO ACTION;
        ALTER TABLE [dbo].[matriz_cupos_publicacion]
            ADD CONSTRAINT [FK_matriz_created_admin] FOREIGN KEY([created_by_admin_id]) REFERENCES [dbo].[administradores]([id]) ON UPDATE NO ACTION ON DELETE SET NULL;
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[matriz_cupos_area]') AND type = N'U')
    BEGIN
        CREATE TABLE [dbo].[matriz_cupos_area](
            [matriz_area_id] INT IDENTITY(1,1) NOT NULL,
            [matriz_id] INT NOT NULL,
            [area_id] INT NOT NULL,
            [dia_semana] TINYINT NOT NULL CONSTRAINT [DF_matriz_area_dia] DEFAULT ((1)),
            [cupos_disponibles] INT NOT NULL CONSTRAINT [DF_matriz_area_disp] DEFAULT ((0)),
            [cupos_usados] INT NOT NULL CONSTRAINT [DF_matriz_area_usados] DEFAULT ((0)),
        CONSTRAINT [PK_matriz_area] PRIMARY KEY CLUSTERED ([matriz_area_id] ASC)
        );
        CREATE UNIQUE NONCLUSTERED INDEX [UQ_matriz_area] ON [dbo].[matriz_cupos_area]([matriz_id],[area_id],[dia_semana]);
        ALTER TABLE [dbo].[matriz_cupos_area]
            ADD CONSTRAINT [FK_matriz_area_pub] FOREIGN KEY([matriz_id]) REFERENCES [dbo].[matriz_cupos_publicacion]([matriz_id]) ON UPDATE CASCADE ON DELETE CASCADE;
        ALTER TABLE [dbo].[matriz_cupos_area]
            ADD CONSTRAINT [FK_matriz_area_area] FOREIGN KEY([area_id]) REFERENCES [dbo].[area]([area_id]) ON UPDATE CASCADE ON DELETE NO ACTION;
        ALTER TABLE [dbo].[matriz_cupos_area]
            ADD CONSTRAINT [CK_matriz_area_dia] CHECK ([dia_semana] >= 1 AND [dia_semana] <= 7);
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[matriz_cupos_franja]') AND type = N'U')
    BEGIN
        CREATE TABLE [dbo].[matriz_cupos_franja](
            [matriz_franja_id] INT IDENTITY(1,1) NOT NULL,
            [matriz_id] INT NOT NULL,
            [franja_id] INT NOT NULL,
            [dia_semana] TINYINT NOT NULL CONSTRAINT [DF_matriz_franja_dia] DEFAULT ((1)),
            [cupos_disponibles] INT NOT NULL CONSTRAINT [DF_matriz_franja_disp] DEFAULT ((0)),
            [cupos_usados] INT NOT NULL CONSTRAINT [DF_matriz_franja_usados] DEFAULT ((0)),
        CONSTRAINT [PK_matriz_franja] PRIMARY KEY CLUSTERED ([matriz_franja_id] ASC)
        );
        CREATE UNIQUE NONCLUSTERED INDEX [UQ_matriz_franja] ON [dbo].[matriz_cupos_franja]([matriz_id],[franja_id],[dia_semana]);
        ALTER TABLE [dbo].[matriz_cupos_franja]
            ADD CONSTRAINT [FK_matriz_franja_pub] FOREIGN KEY([matriz_id]) REFERENCES [dbo].[matriz_cupos_publicacion]([matriz_id]) ON UPDATE CASCADE ON DELETE CASCADE;
        ALTER TABLE [dbo].[matriz_cupos_franja]
            ADD CONSTRAINT [FK_matriz_franja_franja] FOREIGN KEY([franja_id]) REFERENCES [dbo].[franja_horaria]([franja_id]) ON UPDATE CASCADE ON DELETE NO ACTION;
        ALTER TABLE [dbo].[matriz_cupos_franja]
            ADD CONSTRAINT [CK_matriz_franja_dia] CHECK ([dia_semana] >= 1 AND [dia_semana] <= 7);
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM modulo WHERE codigo = 'admin.panel')
        INSERT INTO modulo (codigo, nombre, activo) VALUES ('admin.panel', 'Panel Admin', 1);
    IF NOT EXISTS (SELECT 1 FROM modulo WHERE codigo = 'solicitud')
        INSERT INTO modulo (codigo, nombre, activo) VALUES ('solicitud', 'Solicitudes', 1);
    IF NOT EXISTS (SELECT 1 FROM modulo WHERE codigo = 'config')
        INSERT INTO modulo (codigo, nombre, activo) VALUES ('config', 'Configuracion', 1);
    IF NOT EXISTS (SELECT 1 FROM modulo WHERE codigo = 'matriz')
        INSERT INTO modulo (codigo, nombre, activo) VALUES ('matriz', 'Matriz Cupos', 1);
    IF NOT EXISTS (SELECT 1 FROM modulo WHERE codigo = 'estadistica')
        INSERT INTO modulo (codigo, nombre, activo) VALUES ('estadistica', 'Estadisticas', 1);
    """,
    """
    DECLARE @mod_admin INT = (SELECT modulo_id FROM modulo WHERE codigo = 'admin.panel');
    DECLARE @mod_sol INT = (SELECT modulo_id FROM modulo WHERE codigo = 'solicitud');
    DECLARE @mod_cfg INT = (SELECT modulo_id FROM modulo WHERE codigo = 'config');
    DECLARE @mod_matriz INT = (SELECT modulo_id FROM modulo WHERE codigo = 'matriz');
    DECLARE @mod_est INT = (SELECT modulo_id FROM modulo WHERE codigo = 'estadistica');

    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_admin AND accion = 'view') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_admin, 'view', 'Ver panel administrador', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_sol AND accion = 'create') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_sol, 'create', 'Crear solicitudes', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_sol AND accion = 'view') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_sol, 'view', 'Ver solicitudes', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_sol AND accion = 'edit') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_sol, 'edit', 'Editar estado solicitudes', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_cfg AND accion = 'view') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_cfg, 'view', 'Ver configuración', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_cfg AND accion = 'create') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_cfg, 'create', 'Crear configuración', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_cfg AND accion = 'edit') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_cfg, 'edit', 'Editar configuración', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_cfg AND accion = 'delete') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_cfg, 'delete', 'Eliminar configuración', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_matriz AND accion = 'view') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_matriz, 'view', 'Ver matriz cupos', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_matriz AND accion = 'edit') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_matriz, 'edit', 'Editar borrador matriz', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_matriz AND accion = 'publish') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_matriz, 'publish', 'Publicar matriz', 1);
    IF NOT EXISTS (SELECT 1 FROM permiso WHERE modulo_id = @mod_est AND accion = 'view') INSERT INTO permiso (modulo_id, accion, descripcion, activo) VALUES (@mod_est, 'view', 'Ver estadisticas', 1);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM rol WHERE codigo = 'ADMIN_MASTER')
        INSERT INTO rol (codigo, nombre, activo) VALUES ('ADMIN_MASTER', 'Administrador Master', 1);
    """,
    """
    DECLARE @rol_admin INT = (SELECT rol_id FROM rol WHERE codigo = 'ADMIN_MASTER');
    IF @rol_admin IS NOT NULL
    BEGIN
        INSERT INTO rol_permiso (rol_id, permiso_id)
        SELECT @rol_admin, p.permiso_id
        FROM permiso p
        WHERE NOT EXISTS (
            SELECT 1 FROM rol_permiso rp WHERE rp.rol_id = @rol_admin AND rp.permiso_id = p.permiso_id
        );

                INSERT INTO admin_rol (admin_id, rol_id)
                SELECT a.id, @rol_admin
                FROM administradores a
                WHERE a.usuario IN ('admin', 'admin_master')
                    AND NOT EXISTS (
                            SELECT 1 FROM admin_rol ar WHERE ar.admin_id = a.id AND ar.rol_id = @rol_admin
                    );
    END
    """,
]

for i, stmt in enumerate(SQL_STATEMENTS, start=1):
    print(f"[{i}/{len(SQL_STATEMENTS)}] Ejecutando migracion...")
    execute_update(stmt)

print("Migracion completada")
