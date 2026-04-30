"""
Script para poblar las tablas de lookup con datos iniciales.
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


def populate_lookup_tables():
    """Pobla las tablas de lookup con datos iniciales."""
    try:
        conn = pyodbc.connect(connection_string)
        cursor = conn.cursor()

        unidades = [
            ("RH", "Recursos Humanos"),
            ("TI", "Tecnologia de la Informacion"),
            ("FIN", "Finanzas"),
            ("OPS", "Operaciones"),
            ("MKT", "Marketing"),
            ("VEN", "Ventas")
        ]
        for codigo, nombre in unidades:
            cursor.execute("INSERT INTO unidad_funcional (codigo, nombre) VALUES (?, ?)", (codigo, nombre))

        areas = ["Administracion", "Desarrollo", "Soporte", "Consultoria", "Auditoria"]
        for area in areas:
            cursor.execute("INSERT INTO area (nombre) VALUES (?)", (area,))

        actividades = ["Capacitacion", "Reunion", "Evento", "Presentacion", "Taller"]
        for actividad in actividades:
            cursor.execute("INSERT INTO actividad (nombre) VALUES (?)", (actividad,))

        lugares = [
            "Sala de Conferencias A",
            "Sala de Conferencias B",
            "Auditorio Principal",
            "Sala de Reuniones 1",
            "Sala de Reuniones 2"
        ]
        for lugar in lugares:
            cursor.execute("INSERT INTO lugar (nombre) VALUES (?)", (lugar,))

        franjas = [
            ("Manana", "08:00", "12:00"),
            ("Tarde", "13:00", "17:00"),
            ("Noche", "18:00", "22:00")
        ]
        for label, inicio, fin in franjas:
            cursor.execute(
                "INSERT INTO franja_horaria (label, hora_inicio, hora_fin) VALUES (?, ?, ?)",
                (label, inicio, fin)
            )

        conn.commit()
        conn.close()
        print("Tablas de lookup pobladas correctamente.")
        return True
    except Exception as e:
        print(f"Error poblando tablas: {e}")
        db_logger.error(f"Error poblando tablas: {e}")
        return False


if __name__ == "__main__":
    success = populate_lookup_tables()
    if success:
        print("Tablas pobladas exitosamente.")
    else:
        print("Error poblando las tablas.")
