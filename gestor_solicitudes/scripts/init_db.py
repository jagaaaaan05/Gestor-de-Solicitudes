"""Inicializa SQL Server usando un unico archivo canónico de esquema.

Fuente de verdad:
  sql/gestor_solicitudes_schema_improved.sql

Este script elimina duplicidad de definiciones SQL embebidas en Python.
"""

import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from KERNEL.logger import db_logger


load_dotenv(override=True)


def _build_sqlcmd_command(sql_file: Path) -> list[str]:
    server = os.getenv("DB_SERVER", "localhost")
    database = os.getenv("DB_DATABASE", "master")

    cmd = ["sqlcmd", "-S", server]

    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    trusted = (os.getenv("DB_TRUSTED_CONNECTION", "yes") or "yes").strip().lower() in {
        "1",
        "true",
        "yes",
        "y",
    }

    if db_user and db_password and not trusted:
        cmd.extend(["-U", db_user, "-P", db_password])
    else:
        cmd.append("-E")

    cmd.extend(["-d", database, "-i", str(sql_file), "-b"])
    return cmd


def create_database_from_sql_file() -> None:
    sql_file = ROOT_DIR / "sql" / "gestor_solicitudes_schema_improved.sql"
    if not sql_file.exists():
        raise FileNotFoundError(f"No se encontro el archivo SQL canónico: {sql_file}")

    cmd = _build_sqlcmd_command(sql_file)
    db_logger.info("Inicializando base de datos desde archivo canónico SQL")
    db_logger.info(f"Comando: {' '.join(cmd)}")

    completed = subprocess.run(cmd, capture_output=True, text=True)
    if completed.returncode != 0:
        db_logger.error("Fallo ejecutando sqlcmd para inicializar BD")
        if completed.stdout:
            print(completed.stdout)
        if completed.stderr:
            print(completed.stderr)
        raise RuntimeError("No fue posible inicializar la base de datos desde el archivo SQL canónico")

    if completed.stdout:
        print(completed.stdout)
    db_logger.info("Base de datos inicializada correctamente")


if __name__ == "__main__":
    try:
        print("Iniciando inicializacion de base de datos (archivo SQL canónico)...")
        create_database_from_sql_file()
        print("Inicializacion completada")
    except Exception as exc:
        db_logger.error(f"Error durante la inicializacion de BD: {exc}")
        print(f"Error: {exc}")
        raise
