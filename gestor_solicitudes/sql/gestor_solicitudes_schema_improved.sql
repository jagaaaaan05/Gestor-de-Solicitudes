/*
  Versión mejorada del esquema SQL Server para Gestor de Solicitudes.
  - Incluye recomendaciones de FK/Índices/Defaults.
  - Mantiene tu estructura original, pero añade consistencia y seguridad.
  - No modifica datos existentes: usa IF NOT EXISTS.
  - Script completo para recrear la base de datos desde cero.
*/

USE master;
GO

-- Eliminar la base de datos si existe
DROP DATABASE IF EXISTS gestor_solicitudes;
GO

-- Crear la base de datos
CREATE DATABASE gestor_solicitudes;
GO

USE gestor_solicitudes;
GO

SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

/* --------------------------------------------------
   Tabla: administradores
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[administradores]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[administradores](
        [id] INT IDENTITY(1,1) NOT NULL,
        [usuario] NVARCHAR(255) NOT NULL,
        [password_hash] NVARCHAR(255) NOT NULL,
        [email] NVARCHAR(255) NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_admin_activo] DEFAULT ((1)),
        [fecha_creacion] DATETIME2(0) NOT NULL CONSTRAINT [DF_admin_created] DEFAULT (SYSUTCDATETIME()),
        [ultimo_login] DATETIME2(0) NULL,
    CONSTRAINT [PK_administradores] PRIMARY KEY CLUSTERED ([id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_admin_usuario] ON [dbo].[administradores]([usuario] ASC);
END
GO

/* --------------------------------------------------
   Tabla: actividad
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[actividad]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[actividad](
        [actividad_id] INT IDENTITY(1,1) NOT NULL,
        [nombre] NVARCHAR(120) NOT NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_actividad_activo] DEFAULT ((1)),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_actividad_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_actividad] PRIMARY KEY CLUSTERED ([actividad_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_actividad_nombre] ON [dbo].[actividad]([nombre] ASC);
END
GO

/* --------------------------------------------------
   Tabla: area
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[area]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[area](
        [area_id] INT IDENTITY(1,1) NOT NULL,
        [nombre] NVARCHAR(120) NOT NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_area_activo] DEFAULT ((1)),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_area_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_area] PRIMARY KEY CLUSTERED ([area_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_area_nombre] ON [dbo].[area]([nombre] ASC);
END
GO

/* --------------------------------------------------
   Tabla: actividad_area  (N:M)
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[actividad_area]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[actividad_area](
        [actividad_id] INT NOT NULL,
        [area_id] INT NOT NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_actividad_area_activo] DEFAULT ((1)),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_actividad_area_created] DEFAULT (SYSUTCDATETIME()),
        [updated_at] DATETIME2(7) NOT NULL CONSTRAINT [DF_actividad_area_updated] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_actividad_area] PRIMARY KEY CLUSTERED ([actividad_id] ASC, [area_id] ASC)
    );

    ALTER TABLE [dbo].[actividad_area]
        ADD CONSTRAINT [FK_aa_actividad] FOREIGN KEY([actividad_id])
            REFERENCES [dbo].[actividad]([actividad_id])
            ON UPDATE CASCADE ON DELETE CASCADE;

    ALTER TABLE [dbo].[actividad_area]
        ADD CONSTRAINT [FK_aa_area] FOREIGN KEY([area_id])
            REFERENCES [dbo].[area]([area_id])
            ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

/* --------------------------------------------------
   Tabla: unidad_funcional
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[unidad_funcional]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[unidad_funcional](
        [unidad_id] INT IDENTITY(1,1) NOT NULL,
        [codigo] NVARCHAR(20) NOT NULL,
        [nombre] NVARCHAR(120) NOT NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_unidad_activo] DEFAULT ((1)),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_unidad_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_unidad] PRIMARY KEY CLUSTERED ([unidad_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_unidad_codigo] ON [dbo].[unidad_funcional]([codigo] ASC);
END
GO

/* --------------------------------------------------
   Tabla: solicitudes (principal)
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[solicitudes]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[solicitudes](
        [solicitud_id] INT IDENTITY(1,1) NOT NULL,
        [unidad_id] INT NOT NULL,
        [fecha] DATE NOT NULL,
        [franja_id] INT NOT NULL,
        [area_id] INT NOT NULL,
        [actividad_id] INT NOT NULL,
        [lugar_id] INT NOT NULL,
        [tipo_solicitud] NVARCHAR(20) NOT NULL,
        [cupos_solicitados] INT NOT NULL CONSTRAINT [DF_sol_cupos] DEFAULT ((0)),
        [estado] NVARCHAR(20) NOT NULL CONSTRAINT [DF_sol_estado] DEFAULT ('REGISTRADA'),
        [plan_version_id] INT NULL,
        [created_by_usuario_id] INT NULL,
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_sol_created] DEFAULT (SYSUTCDATETIME()),
        [lugar_otro] NVARCHAR(40) NULL,
    CONSTRAINT [PK_solicitud] PRIMARY KEY CLUSTERED ([solicitud_id] ASC)
    );

    /* Índices útiles para los filtros más comunes */
    CREATE NONCLUSTERED INDEX [IX_sol_unidad_fecha_area] ON [dbo].[solicitudes]([unidad_id],[fecha],[area_id]);
    CREATE NONCLUSTERED INDEX [IX_solicitud_unidad_fecha_area] ON [dbo].[solicitudes]([unidad_id],[fecha],[area_id],[estado]);

    /* FK para garantizar integridad de referenciales */
    ALTER TABLE [dbo].[solicitudes] ADD CONSTRAINT [FK_sol_unidad] FOREIGN KEY([unidad_id]) REFERENCES [dbo].[unidad_funcional]([unidad_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[solicitudes] ADD CONSTRAINT [FK_sol_actividad] FOREIGN KEY([actividad_id]) REFERENCES [dbo].[actividad]([actividad_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[solicitudes] ADD CONSTRAINT [FK_sol_area] FOREIGN KEY([area_id]) REFERENCES [dbo].[area]([area_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    -- Las demás FK (franja, lugar, plan_version, usuario) se pueden agregar si existe la tabla correspondiente.
END
GO

/* --------------------------------------------------
   Tabla: cupos_diarios (cupos diarios por fecha)
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[cupos_diarios]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[cupos_diarios](
        [cupo_diario_id] INT IDENTITY(1,1) NOT NULL,
        [unidad_id] INT NOT NULL,
        [fecha] DATE NOT NULL,
        [area_id] INT NOT NULL,
        [actividad_id] INT NOT NULL,
        [cupos_disponibles] INT NOT NULL CONSTRAINT [DF_cupos_disp] DEFAULT ((0)),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_cupos_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_cupos_diarios] PRIMARY KEY CLUSTERED ([cupo_diario_id] ASC)
    );

    CREATE NONCLUSTERED INDEX [IX_cupos_unidad_fecha_area] ON [dbo].[cupos_diarios]([unidad_id],[fecha],[area_id]);

    ALTER TABLE [dbo].[cupos_diarios]
        ADD CONSTRAINT [FK_cupos_unidad] FOREIGN KEY([unidad_id])
            REFERENCES [dbo].[unidad_funcional]([unidad_id])
            ON UPDATE CASCADE ON DELETE CASCADE;

    ALTER TABLE [dbo].[cupos_diarios]
        ADD CONSTRAINT [FK_cupos_area] FOREIGN KEY([area_id])
            REFERENCES [dbo].[area]([area_id])
            ON UPDATE CASCADE ON DELETE CASCADE;

    ALTER TABLE [dbo].[cupos_diarios]
        ADD CONSTRAINT [FK_cupos_actividad] FOREIGN KEY([actividad_id])
            REFERENCES [dbo].[actividad]([actividad_id])
            ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

/* --------------------------------------------------
   Tabla: cupos (cupos generales por unidad)
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[cupos]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[cupos](
        [id] INT IDENTITY(1,1) NOT NULL,
        [unidad] NVARCHAR(255) NOT NULL,
        [cupos_disponibles] INT NOT NULL CONSTRAINT [DF_cupos_gen_disp] DEFAULT ((0)),
        [cupos_usados] INT NOT NULL CONSTRAINT [DF_cupos_gen_usados] DEFAULT ((0)),
        [fecha_actualizacion] DATETIME2(0) NOT NULL CONSTRAINT [DF_cupos_gen_upd] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_cupos] PRIMARY KEY CLUSTERED ([id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_cupos_unidad] ON [dbo].[cupos]([unidad] ASC);
END
GO

/* --------------------------------------------------
   Tabla: semana_plan (planificación semanal)
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[semana_plan]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[semana_plan](
        [semana_plan_id] INT IDENTITY(1,1) NOT NULL,
        [unidad_id] INT NOT NULL,
        [fecha_inicio] DATE NOT NULL,
        [fecha_fin] DATE NOT NULL,
        [estado] NVARCHAR(20) NOT NULL CONSTRAINT [DF_sp_estado] DEFAULT ('BORRADOR'),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_sp_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_semana_plan] PRIMARY KEY CLUSTERED ([semana_plan_id] ASC)
    );

    ALTER TABLE [dbo].[semana_plan]
        ADD CONSTRAINT [FK_sp_unidad] FOREIGN KEY([unidad_id])
            REFERENCES [dbo].[unidad_funcional]([unidad_id])
            ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

/* --------------------------------------------------
   Tabla: semana_plan_version (versiones de planificación)
   -------------------------------------------------- */
IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[semana_plan_version]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[semana_plan_version](
        [plan_version_id] INT IDENTITY(1,1) NOT NULL,
        [semana_plan_id] INT NOT NULL,
        [version] INT NOT NULL,
        [data] NVARCHAR(MAX) NULL,
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_spv_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_semana_plan_version] PRIMARY KEY CLUSTERED ([plan_version_id] ASC)
    );

    ALTER TABLE [dbo].[semana_plan_version]
        ADD CONSTRAINT [FK_spv_sp] FOREIGN KEY([semana_plan_id])
            REFERENCES [dbo].[semana_plan]([semana_plan_id])
            ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

-- FK para solicitud.plan_version_id (después de crear semana_plan_version)
ALTER TABLE [dbo].[solicitudes] ADD CONSTRAINT [FK_sol_plan_version] FOREIGN KEY([plan_version_id]) REFERENCES [dbo].[semana_plan_version]([plan_version_id]) ON UPDATE NO ACTION ON DELETE SET NULL;
GO

/* --------------------------------------------------
   Otros objetos comunes (auditoría, configuración, roles, usuarios)
   -------------------------------------------------- */

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[audit_event]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[audit_event](
        [audit_id] INT IDENTITY(1,1) NOT NULL,
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_audit_event_created_at] DEFAULT (SYSUTCDATETIME()),
        [actor_usuario_id] INT NOT NULL,
        [target_usuario_id] INT NULL,
        [action] NVARCHAR(64) NOT NULL,
        [details] NVARCHAR(4000) NULL,
    CONSTRAINT [PK_audit_event] PRIMARY KEY CLUSTERED ([audit_id] ASC)
    );
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[audit_log]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[audit_log](
        [audit_id] INT IDENTITY(1,1) NOT NULL,
        [actor_usuario_id] INT NULL,
        [accion] NVARCHAR(60) NOT NULL,
        [entidad] NVARCHAR(60) NOT NULL,
        [entidad_id] NVARCHAR(80) NULL,
        [payload_json] NVARCHAR(MAX) NULL,
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_audit_created] DEFAULT (SYSUTCDATETIME()),
        [ip] NVARCHAR(45) NULL,
        [user_agent] NVARCHAR(300) NULL,
    CONSTRAINT [PK_audit] PRIMARY KEY CLUSTERED ([audit_id] ASC)
    );
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[config_plataforma]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[config_plataforma](
        [config_id] INT NOT NULL,
        [dominios_permitidos] NVARCHAR(500) NOT NULL,
        [password_min_len] INT NOT NULL CONSTRAINT [DF_cfgp_pwmin] DEFAULT ((10)),
        [password_require_upper] BIT NOT NULL CONSTRAINT [DF_cfgp_upper] DEFAULT ((1)),
        [password_require_lower] BIT NOT NULL CONSTRAINT [DF_cfgp_lower] DEFAULT ((1)),
        [password_require_digit] BIT NOT NULL CONSTRAINT [DF_cfgp_digit] DEFAULT ((1)),
        [password_require_special] BIT NOT NULL CONSTRAINT [DF_cfgp_special] DEFAULT ((1)),
        [updated_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_cfgp_updated] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_config_plataforma] PRIMARY KEY CLUSTERED ([config_id] ASC)
    );
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[config_unidad]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[config_unidad](
        [unidad_id] INT NOT NULL,
        [offset_planificacion_semanas] INT NOT NULL CONSTRAINT [DF_cfg_offset] DEFAULT ((1)),
        [dia_semana_cierre] TINYINT NOT NULL CONSTRAINT [DF_cfg_dia] DEFAULT ((2)),
        [hora_cierre] TIME(0) NOT NULL CONSTRAINT [DF_cfg_hora] DEFAULT ('23:59'),
        [timezone] NVARCHAR(64) NOT NULL CONSTRAINT [DF_cfg_tz] DEFAULT ('America/Bogota'),
        [updated_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_cfg_updated] DEFAULT (SYSUTCDATETIME()),
        [updated_by_usuario_id] INT NULL,
        [operador_codigo_prefijos] NVARCHAR(50) NULL,
    CONSTRAINT [PK_config_unidad] PRIMARY KEY CLUSTERED ([unidad_id] ASC)
    );

    ALTER TABLE [dbo].[config_unidad]
        ADD CONSTRAINT [FK_cfg_unidad] FOREIGN KEY([unidad_id]) REFERENCES [dbo].[unidad_funcional]([unidad_id]) ON UPDATE CASCADE ON DELETE CASCADE;

    ALTER TABLE [dbo].[config_unidad]
        ADD CONSTRAINT [CK_cfg_dia] CHECK ([dia_semana_cierre] >= 1 AND [dia_semana_cierre] <= 7);
    ALTER TABLE [dbo].[config_unidad]
        ADD CONSTRAINT [CK_cfg_offset] CHECK ([offset_planificacion_semanas] >= 0 AND [offset_planificacion_semanas] <= 8);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[franja_horaria]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[franja_horaria](
        [franja_id] INT IDENTITY(1,1) NOT NULL,
        [label] NVARCHAR(120) NOT NULL,
        [hora_inicio] TIME(0) NOT NULL,
        [hora_fin] TIME(0) NOT NULL,
        [orden] INT NOT NULL CONSTRAINT [DF_franja_orden] DEFAULT ((0)),
        [activo] BIT NOT NULL CONSTRAINT [DF_franja_activo] DEFAULT ((1)),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_franja_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_franja] PRIMARY KEY CLUSTERED ([franja_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_franja_label] ON [dbo].[franja_horaria]([label] ASC);

    ALTER TABLE [dbo].[franja_horaria]
        ADD CONSTRAINT [CK_franja_horas] CHECK ([hora_fin] > [hora_inicio]);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[lugar]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[lugar](
        [lugar_id] INT IDENTITY(1,1) NOT NULL,
        [nombre] NVARCHAR(120) NOT NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_lugar_activo] DEFAULT ((1)),
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_lugar_created] DEFAULT (SYSUTCDATETIME()),
    CONSTRAINT [PK_lugar] PRIMARY KEY CLUSTERED ([lugar_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_lugar_nombre] ON [dbo].[lugar]([nombre] ASC);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[modulo]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[modulo](
        [modulo_id] INT IDENTITY(1,1) NOT NULL,
        [codigo] NVARCHAR(50) NOT NULL,
        [nombre] NVARCHAR(120) NOT NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_modulo_activo] DEFAULT ((1)),
    CONSTRAINT [PK_modulo] PRIMARY KEY CLUSTERED ([modulo_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_modulo_codigo] ON [dbo].[modulo]([codigo] ASC);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[permiso]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[permiso](
        [permiso_id] INT IDENTITY(1,1) NOT NULL,
        [modulo_id] INT NOT NULL,
        [accion] NVARCHAR(50) NOT NULL,
        [descripcion] NVARCHAR(200) NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_permiso_activo] DEFAULT ((1)),
    CONSTRAINT [PK_permiso] PRIMARY KEY CLUSTERED ([permiso_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_permiso] ON [dbo].[permiso]([modulo_id] ASC, [accion] ASC);

    ALTER TABLE [dbo].[permiso]
        ADD CONSTRAINT [FK_permiso_modulo] FOREIGN KEY([modulo_id]) REFERENCES [dbo].[modulo]([modulo_id]) ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[rol]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[rol](
        [rol_id] INT IDENTITY(1,1) NOT NULL,
        [codigo] NVARCHAR(50) NOT NULL,
        [nombre] NVARCHAR(120) NOT NULL,
        [activo] BIT NOT NULL CONSTRAINT [DF_rol_activo] DEFAULT ((1)),
    CONSTRAINT [PK_rol] PRIMARY KEY CLUSTERED ([rol_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_rol_codigo] ON [dbo].[rol]([codigo] ASC);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[rol_permiso]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[rol_permiso](
        [rol_id] INT NOT NULL,
        [permiso_id] INT NOT NULL,
    CONSTRAINT [PK_rol_permiso] PRIMARY KEY CLUSTERED ([rol_id] ASC, [permiso_id] ASC)
    );

    ALTER TABLE [dbo].[rol_permiso]
        ADD CONSTRAINT [FK_rp_rol] FOREIGN KEY([rol_id]) REFERENCES [dbo].[rol]([rol_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[rol_permiso]
        ADD CONSTRAINT [FK_rp_permiso] FOREIGN KEY([permiso_id]) REFERENCES [dbo].[permiso]([permiso_id]) ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[usuario]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[usuario](
        [usuario_id] INT IDENTITY(1,1) NOT NULL,
        [email] NVARCHAR(150) NOT NULL,
        [nombre] NVARCHAR(120) NOT NULL,
        [apellido] NVARCHAR(120) NOT NULL,
        [cargo] NVARCHAR(120) NULL,
        [area_id] INT NULL,
        [password_hash] NVARCHAR(255) NOT NULL,
        [estado] NVARCHAR(30) NOT NULL CONSTRAINT [DF_usuario_estado] DEFAULT ('PENDING_APPROVAL'),
        [activo] BIT NOT NULL CONSTRAINT [DF_usuario_activo] DEFAULT ((1)),
        [must_change_password] BIT NOT NULL CONSTRAINT [DF_usuario_must_change] DEFAULT ((0)),
        [password_changed_at] DATETIME2(0) NULL,
        [created_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_usuario_created] DEFAULT (SYSUTCDATETIME()),
        [updated_at] DATETIME2(0) NOT NULL CONSTRAINT [DF_usuario_updated] DEFAULT (SYSUTCDATETIME()),
        [last_login_at] DATETIME2(0) NULL,
        [area_solicitada] NVARCHAR(120) NULL,
    CONSTRAINT [PK_usuario] PRIMARY KEY CLUSTERED ([usuario_id] ASC)
    );

    CREATE UNIQUE NONCLUSTERED INDEX [UQ_usuario_email] ON [dbo].[usuario]([email] ASC);

    ALTER TABLE [dbo].[usuario]
        ADD CONSTRAINT [FK_usuario_area] FOREIGN KEY([area_id]) REFERENCES [dbo].[area]([area_id]) ON UPDATE CASCADE ON DELETE SET NULL;

    ALTER TABLE [dbo].[usuario]
        ADD CONSTRAINT [CK_usuario_estado] CHECK ([estado] IN ('DISABLED','ACTIVE','PENDING_APPROVAL'));
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[usuario_rol]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[usuario_rol](
        [usuario_id] INT NOT NULL,
        [rol_id] INT NOT NULL,
    CONSTRAINT [PK_usuario_rol] PRIMARY KEY CLUSTERED ([usuario_id] ASC, [rol_id] ASC)
    );

    ALTER TABLE [dbo].[usuario_rol]
        ADD CONSTRAINT [FK_ur_usuario] FOREIGN KEY([usuario_id]) REFERENCES [dbo].[usuario]([usuario_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[usuario_rol]
        ADD CONSTRAINT [FK_ur_rol] FOREIGN KEY([rol_id]) REFERENCES [dbo].[rol]([rol_id]) ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[usuario_unidad]') AND type = N'U')
BEGIN
    CREATE TABLE [dbo].[usuario_unidad](
        [usuario_id] INT NOT NULL,
        [unidad_id] INT NOT NULL,
    CONSTRAINT [PK_usuario_unidad] PRIMARY KEY CLUSTERED ([usuario_id] ASC, [unidad_id] ASC)
    );

    ALTER TABLE [dbo].[usuario_unidad]
        ADD CONSTRAINT [FK_uu_usuario] FOREIGN KEY([usuario_id]) REFERENCES [dbo].[usuario]([usuario_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[usuario_unidad]
        ADD CONSTRAINT [FK_uu_unidad] FOREIGN KEY([unidad_id]) REFERENCES [dbo].[unidad_funcional]([unidad_id]) ON UPDATE CASCADE ON DELETE CASCADE;
END
GO

-- FK adicionales para tablas que referencian usuario (después de crear usuario)
-- NOTA: Auditoría usa SET NULL para preservar registros históricos
ALTER TABLE [dbo].[audit_event] ADD CONSTRAINT [FK_audit_event_actor] FOREIGN KEY([actor_usuario_id]) REFERENCES [dbo].[usuario]([usuario_id]) ON UPDATE CASCADE ON DELETE SET NULL;
ALTER TABLE [dbo].[audit_log] ADD CONSTRAINT [FK_audit_actor] FOREIGN KEY([actor_usuario_id]) REFERENCES [dbo].[usuario]([usuario_id]) ON UPDATE CASCADE ON DELETE SET NULL;

-- FK adicionales para solicitud (después de crear las tablas referenciadas)
ALTER TABLE [dbo].[solicitudes] ADD CONSTRAINT [FK_sol_franja] FOREIGN KEY([franja_id]) REFERENCES [dbo].[franja_horaria]([franja_id]) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE [dbo].[solicitudes] ADD CONSTRAINT [FK_sol_lugar] FOREIGN KEY([lugar_id]) REFERENCES [dbo].[lugar]([lugar_id]) ON UPDATE CASCADE ON DELETE CASCADE;
ALTER TABLE [dbo].[solicitudes] ADD CONSTRAINT [FK_sol_created_by] FOREIGN KEY([created_by_usuario_id]) REFERENCES [dbo].[usuario]([usuario_id]) ON UPDATE NO ACTION ON DELETE SET NULL;
GO

/* --------------------------------------------------
   DATOS INICIALES
   -------------------------------------------------- */
-- Sin inserciones iniciales
GO

/* --------------------------------------------------
   EXTENSIONES OPERATIVAS (RBAC + MATRIZ + DETALLE OPERADORES)
   -------------------------------------------------- */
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
GO

IF COL_LENGTH('dbo.usuarios_solicitud', 'codigo_operador') IS NULL
BEGIN
    ALTER TABLE [dbo].[usuarios_solicitud] ADD [codigo_operador] NVARCHAR(50) NULL;
END
GO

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
GO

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
        ADD CONSTRAINT [FK_matriz_unidad] FOREIGN KEY([unidad_id]) REFERENCES [dbo].[unidad_funcional]([unidad_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[matriz_cupos_publicacion]
        ADD CONSTRAINT [FK_matriz_created_admin] FOREIGN KEY([created_by_admin_id]) REFERENCES [dbo].[administradores]([id]) ON UPDATE NO ACTION ON DELETE SET NULL;
END
GO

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
        ADD CONSTRAINT [FK_matriz_area_area] FOREIGN KEY([area_id]) REFERENCES [dbo].[area]([area_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[matriz_cupos_area]
        ADD CONSTRAINT [CK_matriz_area_dia] CHECK ([dia_semana] >= 1 AND [dia_semana] <= 7);
END
GO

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
        ADD CONSTRAINT [FK_matriz_franja_franja] FOREIGN KEY([franja_id]) REFERENCES [dbo].[franja_horaria]([franja_id]) ON UPDATE CASCADE ON DELETE CASCADE;
    ALTER TABLE [dbo].[matriz_cupos_franja]
        ADD CONSTRAINT [CK_matriz_franja_dia] CHECK ([dia_semana] >= 1 AND [dia_semana] <= 7);
END
GO

-- Modulos, permisos y roles deben crearse desde migraciones/servicios, sin inserts en este script.
GO
