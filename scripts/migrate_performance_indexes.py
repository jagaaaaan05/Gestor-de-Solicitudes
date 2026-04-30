"""Crea indices idempotentes para mejorar rendimiento de consultas frecuentes."""
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_update

SQL_STATEMENTS = [
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_usuario_email' AND object_id = OBJECT_ID('dbo.usuario'))
        CREATE NONCLUSTERED INDEX IX_usuario_email ON dbo.usuario(email);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_unidad_nombre' AND object_id = OBJECT_ID('dbo.unidad_funcional'))
        CREATE NONCLUSTERED INDEX IX_unidad_nombre ON dbo.unidad_funcional(nombre);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_unidad_codigo' AND object_id = OBJECT_ID('dbo.unidad_funcional'))
        CREATE NONCLUSTERED INDEX IX_unidad_codigo ON dbo.unidad_funcional(codigo);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_area_nombre' AND object_id = OBJECT_ID('dbo.area'))
        CREATE NONCLUSTERED INDEX IX_area_nombre ON dbo.area(nombre);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_actividad_nombre' AND object_id = OBJECT_ID('dbo.actividad'))
        CREATE NONCLUSTERED INDEX IX_actividad_nombre ON dbo.actividad(nombre);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_lugar_nombre' AND object_id = OBJECT_ID('dbo.lugar'))
        CREATE NONCLUSTERED INDEX IX_lugar_nombre ON dbo.lugar(nombre);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_franja_label_horas' AND object_id = OBJECT_ID('dbo.franja_horaria'))
        CREATE NONCLUSTERED INDEX IX_franja_label_horas ON dbo.franja_horaria(label, hora_inicio, hora_fin);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_usuario_rol_usuario' AND object_id = OBJECT_ID('dbo.usuario_rol'))
        CREATE NONCLUSTERED INDEX IX_usuario_rol_usuario ON dbo.usuario_rol(usuario_id, rol_id);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_admin_rol_admin' AND object_id = OBJECT_ID('dbo.admin_rol'))
        CREATE NONCLUSTERED INDEX IX_admin_rol_admin ON dbo.admin_rol(admin_id, rol_id);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_rol_permiso_rol' AND object_id = OBJECT_ID('dbo.rol_permiso'))
        CREATE NONCLUSTERED INDEX IX_rol_permiso_rol ON dbo.rol_permiso(rol_id, permiso_id);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_solicitudes_fecha' AND object_id = OBJECT_ID('dbo.solicitudes'))
        CREATE NONCLUSTERED INDEX IX_solicitudes_fecha ON dbo.solicitudes(fecha);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_solicitudes_unidad_fecha' AND object_id = OBJECT_ID('dbo.solicitudes'))
        CREATE NONCLUSTERED INDEX IX_solicitudes_unidad_fecha ON dbo.solicitudes(unidad_id, fecha);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_solicitudes_area_franja_fecha' AND object_id = OBJECT_ID('dbo.solicitudes'))
        CREATE NONCLUSTERED INDEX IX_solicitudes_area_franja_fecha ON dbo.solicitudes(area_id, franja_id, fecha);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_matriz_estado_semana' AND object_id = OBJECT_ID('dbo.matriz_cupos_publicacion'))
        CREATE NONCLUSTERED INDEX IX_matriz_estado_semana ON dbo.matriz_cupos_publicacion(unidad_id, semana_inicio, estado, publicado);
    """,
    """
    IF COL_LENGTH('dbo.matriz_cupos_area', 'dia_semana') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_matriz_area_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_area'))
        CREATE NONCLUSTERED INDEX IX_matriz_area_matriz_dia ON dbo.matriz_cupos_area(matriz_id, dia_semana, area_id);
    """,
    """
    IF COL_LENGTH('dbo.matriz_cupos_franja', 'dia_semana') IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_matriz_franja_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_franja'))
        CREATE NONCLUSTERED INDEX IX_matriz_franja_matriz_dia ON dbo.matriz_cupos_franja(matriz_id, dia_semana, franja_id);
    """,
]

for idx, statement in enumerate(SQL_STATEMENTS, start=1):
    print(f"[{idx}/{len(SQL_STATEMENTS)}] Aplicando indice...")
    execute_update(statement)

print("Indices de performance aplicados")
