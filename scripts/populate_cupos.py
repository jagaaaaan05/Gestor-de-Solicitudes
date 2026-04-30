"""
Script para poblar cupos generales por defecto.
"""
import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pyodbc
from dotenv import load_dotenv
from KERNEL.logger import db_logger

load_dotenv(override=True)

server = os.getenv("DB_SERVER")
database = os.getenv("DB_DATABASE")

connection_string = (
    f"DRIVER={{ODBC Driver 17 for SQL Server}};"
    f"SERVER={server};"
    f"DATABASE={database};"
    "Trusted_Connection=yes;"
)


def populate_cupos_generales():
    """Pobla cupos generales por defecto para cada unidad."""
    try:
        conn = pyodbc.connect(connection_string)
        cursor = conn.cursor()

        cursor.execute("SELECT nombre FROM unidad_funcional")
        unidades = cursor.fetchall()
        cupos_por_defecto = 10

        for (unidad_nombre,) in unidades:
            cursor.execute("SELECT COUNT(*) FROM cupos WHERE unidad = ?", (unidad_nombre,))
            existe = cursor.fetchone()[0]
            if existe == 0:
                cursor.execute(
                    "INSERT INTO cupos (unidad, cupos_disponibles, cupos_usados) VALUES (?, ?, 0)",
                    (unidad_nombre, cupos_por_defecto)
                )
                print(f"Cupos generales creados para {unidad_nombre}: {cupos_por_defecto}")

        conn.commit()
        conn.close()
        print("Cupos generales poblados correctamente.")
        return True
    except Exception as e:
        print(f"Error poblando cupos generales: {e}")
        db_logger.error(f"Error poblando cupos generales: {e}")
        return False


if __name__ == "__main__":
    success = populate_cupos_generales()
    if success:
        print("Cupos generales listos.")
    else:
        print("Error poblando cupos generales.")
