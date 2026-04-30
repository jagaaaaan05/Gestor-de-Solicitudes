"""
Servicio de máquina de estados para solicitudes
Define estados válidos y transiciones permitidas entre ellos.
"""
from KERNEL.logger import app_logger

# Estados posibles para una solicitud
ESTADO_BORRADOR = "BORRADOR"
ESTADO_PENDIENTE = "PENDIENTE"
ESTADO_APROBADA = "APROBADA"
ESTADO_RECHAZADA = "RECHAZADA"
ESTADO_COMPLETADA = "COMPLETADA"

TODOS_ESTADOS = {
    ESTADO_BORRADOR,
    ESTADO_PENDIENTE,
    ESTADO_APROBADA,
    ESTADO_RECHAZADA,
    ESTADO_COMPLETADA,
}

# Transiciones permitidas: desde_estado -> lista de estados_destino válidos
TRANSICIONES_VALIDAS = {
    ESTADO_BORRADOR: {ESTADO_PENDIENTE, ESTADO_RECHAZADA},
    ESTADO_PENDIENTE: {ESTADO_APROBADA, ESTADO_RECHAZADA},
    ESTADO_APROBADA: {ESTADO_COMPLETADA, ESTADO_RECHAZADA},
    ESTADO_RECHAZADA: set(),  # No se puede salir de RECHAZADA
    ESTADO_COMPLETADA: set(),  # No se puede salir de COMPLETADA
}

# Estados iniciales permitidos al crear una solicitud
ESTADOS_INICIALES = {ESTADO_BORRADOR, ESTADO_PENDIENTE}


def es_estado_valido(estado):
    """
    Valida que el estado sea uno de los permitidos.
    
    Args:
        estado: Nombre del estado a validar
        
    Returns:
        bool: True si es válido, False si no
    """
    return estado in TODOS_ESTADOS


def puede_transicionar(estado_actual, estado_destino):
    """
    Valida que la transición de estado sea permitida.
    
    Args:
        estado_actual: Estado actual de la solicitud
        estado_destino: Estado al que se intenta cambiar
        
    Returns:
        Tupla (valido: bool, razon: str)
    """
    if not es_estado_valido(estado_actual):
        return False, f"Estado actual '{estado_actual}' no es válido"
    
    if not es_estado_valido(estado_destino):
        return False, f"Estado destino '{estado_destino}' no es válido"
    
    if estado_actual == estado_destino:
        return False, f"Ya está en estado '{estado_actual}'"
    
    destinos_validos = TRANSICIONES_VALIDAS.get(estado_actual, set())
    if estado_destino not in destinos_validos:
        return (
            False,
            f"No permite pasar de '{estado_actual}' a '{estado_destino}'. "
            f"Estados permitidos desde '{estado_actual}': {', '.join(sorted(destinos_validos)) or 'ninguno (estado terminal)'}"
        )
    
    return True, ""


def validar_estado_inicial(estado):
    """
    Valida que el estado sea válido como estado inicial.
    
    Args:
        estado: Estado propuesto como inicial
        
    Returns:
        Tupla (valido: bool, razon: str)
    """
    if not es_estado_valido(estado):
        return False, f"'{estado}' no es un estado válido"
    
    if estado not in ESTADOS_INICIALES:
        return (
            False,
            f"'{estado}' no es un estado inicial válido. "
            f"Estados iniciales permitidos: {', '.join(sorted(ESTADOS_INICIALES))}"
        )
    
    return True, ""
