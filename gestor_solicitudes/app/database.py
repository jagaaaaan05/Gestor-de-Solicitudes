"""
Módulo de conexión y manejo de base de datos SQL Server
"""
import pyodbc
import os
from contextlib import contextmanager
from dotenv import load_dotenv
from KERNEL.logger import db_logger

# Carga variables de entorno desde .env, incluso si ya existen en el entorno
load_dotenv(override=True)

server = os.getenv("DB_SERVER")
database = os.getenv("DB_DATABASE")
driver = os.getenv("DB_DRIVER") or os.getenv("DRIVER", "ODBC Driver 17 for SQL Server")
db_user = os.getenv("DB_USER")
db_password = os.getenv("DB_PASSWORD")
trusted_connection = (os.getenv("DB_TRUSTED_CONNECTION", "yes") or "yes").strip().lower() in {"1", "true", "yes", "y"}
db_timeout = int(os.getenv("DB_TIMEOUT", "10"))


# Context manager global para transacciones explícitas
_transaction_conn = None


@contextmanager
def atomic_transaction():
    """
    Context manager para manejar transacciones ACID explícitas.
    
    Uso:
        try:
            with atomic_transaction() as txn:
                txn.execute(query1, params1)
                txn.execute(query2, params2)
                # Si todo sale bien, auto-commit al salir
        except Exception as e:
            # Auto-rollback si hay error
            raise
    
    Yields:
        Objeto transacción con métodos execute, insert_return_id, close
    """
    conn = None
    try:
        conn = get_connection()
        conn.setdecoding(pyodbc.SQL_CHAR, encoding='utf-8')
        conn.setdecoding(pyodbc.SQL_WCHAR, encoding='utf-8')
        conn.setencoding(encoding='utf-8')
        
        # Iniciar transacción explícita
        cursor = conn.cursor()
        cursor.execute("BEGIN TRANSACTION")
        
        txn = _Transaction(conn, cursor)
        yield txn
        
        # Auto-commit si no hubo excepciones
        conn.commit()
        db_logger.debug("Transacción completada y commiteada")
        
    except Exception as e:
        if conn is not None:
            try:
                conn.rollback()
                db_logger.warning(f"Transacción revocada debido a: {e}")
            except Exception as rollback_err:
                db_logger.error(f"Error revocando transacción: {rollback_err}")
        raise
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


class _Transaction:
    """Objeto helper para ejecutar operaciones dentro de una transacción."""
    
    def __init__(self, conn, cursor):
        self.conn = conn
        self.cursor = cursor
    
    def execute(self, query, params=None):
        """Ejecuta una consulta (INSERT, UPDATE, DELETE, SELECT) sin crear cursores nuevos."""
        if params:
            self.cursor.execute(query, params)
        else:
            self.cursor.execute(query)
        return self.cursor.rowcount
    
    def fetch_one(self, query, params=None):
        """Ejecuta y retorna una fila."""
        if params:
            self.cursor.execute(query, params)
        else:
            self.cursor.execute(query)
        return self.cursor.fetchone()
    
    def fetch_all(self, query, params=None):
        """Ejecuta y retorna todas las filas."""
        if params:
            self.cursor.execute(query, params)
        else:
            self.cursor.execute(query)
        return self.cursor.fetchall()
    
    def insert_return_id(self, query, params=None):
        """Ejecuta INSERT con OUTPUT INSERTED.id y retorna el ID."""
        if params:
            self.cursor.execute(query, params)
        else:
            self.cursor.execute(query)
        result = self.cursor.fetchone()
        return result[0] if result else None
    
    def close(self):
        """Cierra la conexión (generalmente no necesario, el context manager lo hace)."""
        if self.conn:
            self.conn.close()


def _build_connection_string():
    parts = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
        f"Connection Timeout={db_timeout}",
    ]

    if db_user and db_password:
        parts.append(f"UID={db_user}")
        parts.append(f"PWD={db_password}")
    else:
        parts.append(f"Trusted_Connection={'yes' if trusted_connection else 'no'}")

    return ";".join(parts) + ";"

def get_connection():
    """
    Obtiene una conexión a SQL Server
    
    Returns:
        Conexión a SQL Server
        
    Raises:
        Exception: Si falla la conexión
    """
    try:
        conn = pyodbc.connect(_build_connection_string())
        db_logger.debug("Conexión a SQL Server establecida")
        return conn
    except Exception as e:
        db_logger.error(f"Error de conexión a SQL Server: {e}")
        raise

def execute_query(query, params=None):
    """
    Ejecuta una consulta SELECT
    
    Args:
        query: Consulta SQL
        params: Parámetros para la consulta
        
    Returns:
        Lista de filas
    """
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)

        return cursor.fetchall()
    except Exception as e:
        db_logger.error(f"Error ejecutando consulta: {e}")
        raise
    finally:
        if conn is not None:
            conn.close()

def execute_query_single(query, params=None):
    """
    Ejecuta una consulta SELECT que retorna un solo resultado
    
    Args:
        query: Consulta SQL
        params: Parámetros para la consulta
        
    Returns:
        Una única fila o None
    """
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)

        return cursor.fetchone()
    except Exception as e:
        db_logger.error(f"Error ejecutando consulta: {e}")
        raise
    finally:
        if conn is not None:
            conn.close()

def execute_update(query, params=None):
    """
    Ejecuta una consulta INSERT, UPDATE o DELETE
    
    Args:
        query: Consulta SQL
        params: Parámetros para la consulta
        
    Returns:
        Número de filas afectadas
    """
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)

        rows_affected = cursor.rowcount
        conn.commit()

        db_logger.info(f"Consulta ejecutada: {rows_affected} filas afectadas")
        return rows_affected
    except Exception as e:
        if conn is not None:
            conn.rollback()
        db_logger.error(f"Error ejecutando actualización: {e}")
        raise
    finally:
        if conn is not None:
            conn.close()

def execute_insert_return_id(query, params=None):
    """
    Ejecuta una consulta INSERT y retorna el ID generado
    
    Args:
        query: Consulta SQL con OUTPUT INSERTED.id
        params: Parámetros para la consulta
        
    Returns:
        ID del registro insertado
    """
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()

        if params:
            cursor.execute(query, params)
        else:
            cursor.execute(query)

        result = cursor.fetchone()
        inserted_id = result[0] if result else None

        conn.commit()

        db_logger.info(f"Registro insertado con ID: {inserted_id}")
        return inserted_id
    except Exception as e:
        if conn is not None:
            conn.rollback()
        db_logger.error(f"Error insertando registro: {e}")
        raise
    finally:
        if conn is not None:
            conn.close()

def test_connection():
    """
    Prueba la conexión a la base de datos
    
    Returns:
        True si la conexión es exitosa, False en caso contrario
    """
    try:
        conn = get_connection()
        conn.close()
        db_logger.info("Prueba de conexión exitosa")
        return True
    except Exception as e:
        db_logger.error(f"Error en prueba de conexión: {e}")
        return False