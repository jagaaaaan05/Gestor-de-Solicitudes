"""Migracion incremental para habilitar matriz semanal por dia (Lunes-Domingo)."""
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_update

SQL_STATEMENTS = [
    """
    IF COL_LENGTH('dbo.matriz_cupos_area', 'dia_semana') IS NULL
    BEGIN
        ALTER TABLE dbo.matriz_cupos_area ADD dia_semana TINYINT NOT NULL CONSTRAINT DF_matriz_area_dia_mig DEFAULT ((1));
    END
    """,
    """
    IF COL_LENGTH('dbo.matriz_cupos_franja', 'dia_semana') IS NULL
    BEGIN
        ALTER TABLE dbo.matriz_cupos_franja ADD dia_semana TINYINT NOT NULL CONSTRAINT DF_matriz_franja_dia_mig DEFAULT ((1));
    END
    """,
    """
    IF EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UQ_matriz_area' AND object_id = OBJECT_ID('dbo.matriz_cupos_area'))
    BEGIN
        DROP INDEX UQ_matriz_area ON dbo.matriz_cupos_area;
    END
    """,
    """
    IF EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UQ_matriz_franja' AND object_id = OBJECT_ID('dbo.matriz_cupos_franja'))
    BEGIN
        DROP INDEX UQ_matriz_franja ON dbo.matriz_cupos_franja;
    END
    """,
    """
    IF NOT EXISTS (
        SELECT 1
        FROM sys.check_constraints
        WHERE name = 'CK_matriz_area_dia' AND parent_object_id = OBJECT_ID('dbo.matriz_cupos_area')
    )
    BEGIN
        ALTER TABLE dbo.matriz_cupos_area
        ADD CONSTRAINT CK_matriz_area_dia CHECK (dia_semana >= 1 AND dia_semana <= 7);
    END
    """,
    """
    IF NOT EXISTS (
        SELECT 1
        FROM sys.check_constraints
        WHERE name = 'CK_matriz_franja_dia' AND parent_object_id = OBJECT_ID('dbo.matriz_cupos_franja')
    )
    BEGIN
        ALTER TABLE dbo.matriz_cupos_franja
        ADD CONSTRAINT CK_matriz_franja_dia CHECK (dia_semana >= 1 AND dia_semana <= 7);
    END
    """,
    """
    ;WITH dias AS (
        SELECT 2 AS dia UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7
    )
    INSERT INTO dbo.matriz_cupos_area (matriz_id, area_id, dia_semana, cupos_disponibles, cupos_usados)
    SELECT a.matriz_id, a.area_id, d.dia, a.cupos_disponibles, a.cupos_usados
    FROM dbo.matriz_cupos_area a
    CROSS JOIN dias d
    WHERE a.dia_semana = 1
      AND NOT EXISTS (
          SELECT 1
          FROM dbo.matriz_cupos_area x
          WHERE x.matriz_id = a.matriz_id
            AND x.area_id = a.area_id
            AND x.dia_semana = d.dia
      );
    """,
    """
    ;WITH dias AS (
        SELECT 2 AS dia UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7
    )
    INSERT INTO dbo.matriz_cupos_franja (matriz_id, franja_id, dia_semana, cupos_disponibles, cupos_usados)
    SELECT f.matriz_id, f.franja_id, d.dia, f.cupos_disponibles, f.cupos_usados
    FROM dbo.matriz_cupos_franja f
    CROSS JOIN dias d
    WHERE f.dia_semana = 1
      AND NOT EXISTS (
          SELECT 1
          FROM dbo.matriz_cupos_franja x
          WHERE x.matriz_id = f.matriz_id
            AND x.franja_id = f.franja_id
            AND x.dia_semana = d.dia
      );
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UQ_matriz_area' AND object_id = OBJECT_ID('dbo.matriz_cupos_area'))
    BEGIN
        CREATE UNIQUE NONCLUSTERED INDEX UQ_matriz_area ON dbo.matriz_cupos_area(matriz_id, area_id, dia_semana);
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UQ_matriz_franja' AND object_id = OBJECT_ID('dbo.matriz_cupos_franja'))
    BEGIN
        CREATE UNIQUE NONCLUSTERED INDEX UQ_matriz_franja ON dbo.matriz_cupos_franja(matriz_id, franja_id, dia_semana);
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_matriz_area_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_area'))
    BEGIN
        CREATE NONCLUSTERED INDEX IX_matriz_area_matriz_dia ON dbo.matriz_cupos_area(matriz_id, dia_semana, area_id);
    END
    """,
    """
    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_matriz_franja_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_franja'))
    BEGIN
        CREATE NONCLUSTERED INDEX IX_matriz_franja_matriz_dia ON dbo.matriz_cupos_franja(matriz_id, dia_semana, franja_id);
    END
    """,
]

for i, stmt in enumerate(SQL_STATEMENTS, start=1):
    print(f"[{i}/{len(SQL_STATEMENTS)}] Ejecutando migracion matriz por dia...")
    execute_update(stmt)

print("Migracion matriz por dia completada")
