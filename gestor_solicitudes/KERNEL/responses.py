"""
Módulo para respuestas estandarizadas de la API
"""
from flask import jsonify, g


def _request_id():
    try:
        return getattr(g, "request_id", None)
    except Exception:
        return None

def success(data=None, message="Operación exitosa", status_code=200):
    """
    Respuesta exitosa
    
    Args:
        data: Datos a retornar
        message: Mensaje adicional
        status_code: Código HTTP
        
    Returns:
        Tupla con respuesta JSON y código de estado
    """
    response = {
        "status": "success",
        "message": message,
        "data": data,
        "request_id": _request_id(),
    }
    return jsonify(response), status_code

def error(message, error_code=None, status_code=400, details=None):
    """
    Respuesta de error
    
    Args:
        message: Mensaje de error
        error_code: Código de error personalizado
        status_code: Código HTTP
        
    Returns:
        Tupla con respuesta JSON y código de estado
    """
    response = {
        "status": "error",
        "message": message,
        "error_code": error_code,
        "details": details,
        "request_id": _request_id(),
    }
    return jsonify(response), status_code


def business_error(message, error_code="BUSINESS_RULE_VIOLATION", details=None, status_code=422):
    """Respuesta para errores de negocio/validación funcional."""
    return error(message=message, error_code=error_code, status_code=status_code, details=details)

def validation_error(field, message, status_code=422, error_code="VALIDATION_ERROR"):
    """
    Respuesta de error de validación
    
    Args:
        field: Campo que falló la validación
        message: Mensaje de error
        status_code: Código HTTP
        
    Returns:
        Tupla con respuesta JSON y código de estado
    """
    response = {
        "status": "validation_error",
        "field": field,
        "message": message,
        "error_code": error_code,
        "request_id": _request_id(),
    }
    return jsonify(response), status_code

def paginated_response(data, page, per_page, total, status_code=200):
    """
    Respuesta paginada
    
    Args:
        data: Lista de datos
        page: Número de página
        per_page: Registros por página
        total: Total de registros
        status_code: Código HTTP
        
    Returns:
        Tupla con respuesta JSON y código de estado
    """
    response = {
        "status": "success",
        "data": data,
        "request_id": _request_id(),
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page
        }
    }
    return jsonify(response), status_code