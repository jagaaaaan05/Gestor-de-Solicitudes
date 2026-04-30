"""
Módulo de logging centralizado para toda la aplicación
"""
import logging
import os
from datetime import datetime

# Crear directorio de logs si no existe
os.makedirs("logs", exist_ok=True)

# Configurar logger
def setup_logger(name, log_level="INFO"):
    """
    Configura un logger con salida a archivo y consola
    
    Args:
        name: Nombre del logger
        log_level: Nivel de logging (INFO, DEBUG, ERROR, WARNING)
        
    Returns:
        Logger configurado
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper()))

    if logger.handlers:
        return logger
    
    # Formato de log
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Handler para archivo
    log_filename = f"logs/{name}_{datetime.now().strftime('%Y_%m_%d')}.log"
    file_handler = logging.FileHandler(log_filename)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Handler para consola
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    return logger

# Crear loggers específicos
app_logger = setup_logger("app")
db_logger = setup_logger("database")
auth_logger = setup_logger("authentication")
email_logger = setup_logger("email")
file_logger = setup_logger("files")
error_logger = setup_logger("errors")
