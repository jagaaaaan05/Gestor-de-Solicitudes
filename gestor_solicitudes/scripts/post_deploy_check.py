"""Checklist tecnico post-despliegue para validar estado funcional minimo."""
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import execute_query_single


CHECKS = [
    (
        "Tabla audit_log existe",
        "SELECT CASE WHEN OBJECT_ID('dbo.audit_log', 'U') IS NOT NULL THEN 1 ELSE 0 END",
    ),
    (
        "Matriz por dia: columna dia_semana en area",
        "SELECT CASE WHEN COL_LENGTH('dbo.matriz_cupos_area', 'dia_semana') IS NOT NULL THEN 1 ELSE 0 END",
    ),
    (
        "Matriz por dia: columna dia_semana en franja",
        "SELECT CASE WHEN COL_LENGTH('dbo.matriz_cupos_franja', 'dia_semana') IS NOT NULL THEN 1 ELSE 0 END",
    ),
    (
        "Permiso solicitud.create existe",
        """
        SELECT CASE WHEN EXISTS (
            SELECT 1
            FROM permiso p
            INNER JOIN modulo m ON m.modulo_id = p.modulo_id
            WHERE m.codigo = 'solicitud' AND p.accion = 'create'
        ) THEN 1 ELSE 0 END
        """,
    ),
    (
        "Rol GESTOR_SOLICITUDES existe",
        "SELECT CASE WHEN EXISTS (SELECT 1 FROM rol WHERE codigo = 'GESTOR_SOLICITUDES') THEN 1 ELSE 0 END",
    ),
    (
        "Rol ADMIN_OPERATIVO existe",
        "SELECT CASE WHEN EXISTS (SELECT 1 FROM rol WHERE codigo = 'ADMIN_OPERATIVO') THEN 1 ELSE 0 END",
    ),
    (
        "Indice IX_matriz_area_matriz_dia existe",
        "SELECT CASE WHEN EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_matriz_area_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_area')) THEN 1 ELSE 0 END",
    ),
    (
        "Indice IX_matriz_franja_matriz_dia existe",
        "SELECT CASE WHEN EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_matriz_franja_matriz_dia' AND object_id = OBJECT_ID('dbo.matriz_cupos_franja')) THEN 1 ELSE 0 END",
    ),
]


def run_checks():
    ok_count = 0
    print("Checklist post-despliegue")
    for title, sql in CHECKS:
        row = execute_query_single(sql)
        ok = bool(row and row[0] == 1)
        status = "OK" if ok else "FALLO"
        print(f"[{status}] {title}")
        if ok:
            ok_count += 1

    print(f"\nResultado: {ok_count}/{len(CHECKS)} checks en estado OK")
    if ok_count != len(CHECKS):
        raise SystemExit(1)


if __name__ == "__main__":
    run_checks()
