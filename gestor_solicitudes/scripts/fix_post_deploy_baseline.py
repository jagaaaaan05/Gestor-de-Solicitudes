"""Corrige faltantes detectados por scripts/post_deploy_check.py (idempotente)."""
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_update

SQL_STATEMENTS = [
    # Roles base requeridos por checklist
    """
    IF NOT EXISTS (SELECT 1 FROM rol WHERE codigo = 'GESTOR_SOLICITUDES')
        INSERT INTO rol (codigo, nombre, activo) VALUES ('GESTOR_SOLICITUDES', 'Gestor de Solicitudes', 1);
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM rol WHERE codigo = 'ADMIN_OPERATIVO')
        INSERT INTO rol (codigo, nombre, activo) VALUES ('ADMIN_OPERATIVO', 'Administrador Operativo', 1);
    """,
    # Índices requeridos por checklist
    """
    IF COL_LENGTH('dbo.matriz_cupos_area', 'dia_semana') IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM sys.indexes
           WHERE name = 'IX_matriz_area_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_area')
       )
    BEGIN
        CREATE NONCLUSTERED INDEX IX_matriz_area_matriz_dia
            ON dbo.matriz_cupos_area(matriz_id, dia_semana, area_id);
    END
    """,
    """
    IF COL_LENGTH('dbo.matriz_cupos_franja', 'dia_semana') IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM sys.indexes
           WHERE name = 'IX_matriz_franja_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_franja')
       )
    BEGIN
        CREATE NONCLUSTERED INDEX IX_matriz_franja_matriz_dia
            ON dbo.matriz_cupos_franja(matriz_id, dia_semana, franja_id);
    END
    """,
]


def run():
    print("Aplicando correcciones baseline post-deploy...")
    for i, stmt in enumerate(SQL_STATEMENTS, start=1):
        print(f"[{i}/{len(SQL_STATEMENTS)}] Ejecutando ajuste...")
        execute_update(stmt)
    print("Correcciones baseline aplicadas correctamente.")


if __name__ == "__main__":
    run()
