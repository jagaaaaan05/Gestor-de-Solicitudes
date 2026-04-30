"""
Script para inicializar un administrador en la base de datos.
Crea o actualiza el usuario admin con la contrasena especificada.
"""
import os
import sys

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pyodbc
from dotenv import load_dotenv
from KERNEL.security import hash_password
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


def init_admin(username="admin", password="admin123", email="admin@empresa.com"):
    """Inicializa un administrador en la base de datos."""
    try:
        password_hash = hash_password(password)
        conn = pyodbc.connect(connection_string)
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM administradores WHERE usuario = ?", (username,))
        admin = cursor.fetchone()

        if admin:
            cursor.execute(
                "UPDATE administradores SET password_hash = ?, email = ?, activo = 1 WHERE usuario = ?",
                (password_hash, email, username)
            )
            print(f"Administrador '{username}' actualizado correctamente.")
        else:
            cursor.execute(
                "INSERT INTO administradores (usuario, password_hash, email, activo) VALUES (?, ?, ?, 1)",
                (username, password_hash, email)
            )
            print(f"Administrador '{username}' creado correctamente.")

        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"Error inicializando administrador: {e}")
        db_logger.error(f"Error inicializando admin: {e}")
        return False


if __name__ == "__main__":
    username = sys.argv[1] if len(sys.argv) > 1 else "admin"
    password = sys.argv[2] if len(sys.argv) > 2 else "admin123"
    email = sys.argv[3] if len(sys.argv) > 3 else "admin@empresa.com"

    success = init_admin(username, password, email)
    if success:
        print("Administrador listo para usar.")
    else:
        print("No se pudo crear el administrador. Revisa los logs.")
