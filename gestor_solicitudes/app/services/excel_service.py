"""
Servicio para procesar archivos Excel
Lee y valida datos de archivos Excel
"""
import pandas as pd
import os
from io import BytesIO
import unicodedata
from KERNEL.logger import file_logger


def _normalizar_columna(nombre):
    """Normaliza encabezados para facilitar compatibilidad con variaciones comunes."""
    texto = str(nombre or "").strip().lower()
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    texto = texto.replace("_", " ").replace("-", " ")
    texto = " ".join(texto.split())
    return texto


def _renombrar_columnas(df):
    """Mapea variantes frecuentes de encabezados a los nombres esperados."""
    aliases = {
        "codigo": "codigo_operador",
        "codigo operador": "codigo_operador",
        "cod operador": "codigo_operador",
        "operador": "codigo_operador",
        "cedula": "cedula",
        "documento": "cedula",
        "numero documento": "cedula",
        "numero de documento": "cedula",
        "identificacion": "cedula",
        "unidad": "unidad",
        "fecha inoperabilidad": "fecha_inoperabilidad",
        "fecha inoperabilidad (opcional)": "fecha_inoperabilidad",
        "inoperabilidad": "fecha_inoperabilidad",
        "motivo inoperabilidad": "fecha_inoperabilidad",
        "causal inoperabilidad": "fecha_inoperabilidad",
    }

    mapping = {}
    for col in df.columns:
        normalizada = _normalizar_columna(col)
        mapping[col] = aliases.get(normalizada, normalizada)
    return df.rename(columns=mapping)


def _es_nan(valor):
    return pd.isna(valor)


def _limpiar_texto(valor):
    if _es_nan(valor):
        return ""
    return str(valor).strip()


PLANTILLA_COLUMNAS = ["codigo_operador", "cedula", "fecha_inoperabilidad", "unidad"]
PLANTILLA_COLUMNAS_REQUERIDAS = {"codigo_operador", "cedula", "unidad"}
PLANTILLA_COLUMNAS_EXPORT = ["Codigo", "Cedula", "Fecha Inoperabilidad (opcional)", "Unidad"]

# ---------------------------------------------------------------------------
# Restricciones de unidad: prefijo de codigo obligatorio por unidad funcional.
# Clave = nombre de unidad SIN espacios, en minúsculas, sin acentos (normalizado).
# ---------------------------------------------------------------------------
_PREFIJO_CODIGO_POR_UNIDAD = {
    "emasivo10": "32",
    "emasivo16": "34",
}

_NOMBRE_CANONICO_UNIDAD = {
    "emasivo10": "Emasivo 10",
    "emasivo16": "Emasivo 16",
}


def normalizar_unidad(nombre):
    """Normaliza un nombre de unidad: lowercase, sin acentos, sin espacios."""
    texto = str(nombre or "").strip().lower()
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return "".join(texto.split())


def validar_restricciones_unidad_excel(ruta_archivo, nombre_unidad_solicitante):
    """
    Valida que el contenido del Excel cumpla las restricciones de la unidad:
      1. Columna 'Unidad' debe coincidir con la unidad de la solicitud.
      2. Columna 'Codigo' debe empezar con el prefijo asignado a esa unidad.

    Returns:
        (True, []) si todo es correcto.
        (False, list[str]) con los errores detallados por fila si hay problemas.
    """
    clave = normalizar_unidad(nombre_unidad_solicitante)
    prefijo = _PREFIJO_CODIGO_POR_UNIDAD.get(clave)
    nombre_canonico = _NOMBRE_CANONICO_UNIDAD.get(clave, nombre_unidad_solicitante)

    # Si la unidad no tiene restricciones configuradas, se omite la validación.
    if prefijo is None:
        return True, []

    try:
        df = pd.read_excel(ruta_archivo, sheet_name=0)
        df = _renombrar_columnas(df)
    except Exception as e:
        return False, [f"No se pudo leer el archivo para validación: {e}"]

    errores = []
    max_filas = min(len(df), 1000)

    for idx in range(max_filas):
        row = df.iloc[idx]
        num_fila = idx + 2  # fila 1 = encabezado, datos desde fila 2

        # --- Validar columna Unidad ---
        unidad_excel = _limpiar_texto(row.get("unidad", ""))
        if unidad_excel and normalizar_unidad(unidad_excel) != clave:
            errores.append(
                f"Fila {num_fila}: Unidad incorrecta — se encontró '{unidad_excel}', "
                f"se esperaba '{nombre_canonico}'."
            )

        # --- Validar prefijo de Codigo ---
        codigo = _limpiar_texto(row.get("codigo_operador", ""))
        if codigo and not codigo.startswith(prefijo):
            errores.append(
                f"Fila {num_fila}: Código '{codigo}' inválido — los códigos de {nombre_canonico} "
                f"deben comenzar con '{prefijo}'."
            )

    file_logger.info(
        f"Validación restricciones unidad '{nombre_canonico}': "
        f"{len(errores)} error(es) en {max_filas} filas."
    )
    return len(errores) == 0, errores


def leer_operadores_excel(ruta_excel):
    """
    Lee operadores de un archivo Excel
    
    Args:
        ruta_excel: Ruta del archivo Excel
        
    Returns:
        Lista de diccionarios con datos de operadores
        
    Raises:
        Exception: Si el formato del Excel es incorrecto
    """
    try:
        # Verificar que el archivo existe
        if not os.path.exists(ruta_excel):
            raise FileNotFoundError(f"Archivo no encontrado: {ruta_excel}")
        
        # Leer Excel
        df = pd.read_excel(ruta_excel, sheet_name=0)
        df = _renombrar_columnas(df)

        columnas_requeridas = set(PLANTILLA_COLUMNAS_REQUERIDAS)
        columnas_excel = set(df.columns)
        faltantes = sorted(columnas_requeridas - columnas_excel)
        if faltantes:
            raise ValueError(
                "Faltan columnas obligatorias: "
                + ", ".join(faltantes)
                + ". Encabezados esperados: codigo, cedula, unidad. Fecha Inoperabilidad es opcional."
            )
        
        # Limitar la cantidad máxima de filas procesadas por seguridad
        max_registros = 1000
        total_filas = df.shape[0]
        if total_filas > max_registros:
            file_logger.warning(f"El archivo tiene {total_filas} filas; solo se procesarán las primeras {max_registros} filas")
            df = df.head(max_registros)

        # Validar datos
        operadores = []
        for index, row in df.iterrows():
            # Validar que los campos obligatorios no estén vacíos
            codigo_operador = _limpiar_texto(row.get("codigo_operador", ""))
            cedula = _limpiar_texto(row.get("cedula", ""))
            unidad = _limpiar_texto(row.get("unidad", ""))
            fecha_inoperabilidad = _limpiar_texto(row.get("fecha_inoperabilidad", ""))

            if not codigo_operador:
                file_logger.warning(f"Fila {index + 2}: Codigo vacío")
                continue

            if not cedula:
                file_logger.warning(f"Fila {index + 2}: Cedula vacía")
                continue

            if not unidad:
                file_logger.warning(f"Fila {index + 2}: Unidad vacía")
                continue

            operador = {
                # Campos requeridos por la capa de persistencia actual.
                "nombre": f"Operador {codigo_operador}",
                "documento": cedula,
                "correo": f"no-email-{cedula}@local.invalid",
                "cedula": cedula,
                "codigo_operador": codigo_operador,
                "unidad": unidad,
                "fecha_inoperabilidad": fecha_inoperabilidad,
            }
            operadores.append(operador)

        file_logger.info(f"Excel leído exitosamente: {len(operadores)} operadores válidos")
        return operadores
    
    except Exception as e:
        file_logger.error(f"Error leyendo Excel: {e}")
        raise

def validar_archivo_excel(archivo):
    """
    Valida que un archivo sea un Excel válido
    
    Args:
        archivo: Objeto de archivo Flask
        
    Returns:
        Tupla (es_válido, mensaje_error)
    """
    try:
        # Validar extensión
        extension = os.path.splitext(archivo.filename)[1].lower()
        if extension not in [".xlsx", ".xls"]:
            return False, "El archivo debe ser Excel (.xlsx o .xls)"
        
        # Validar que el archivo no esté vacío (sin depender de content_length)
        archivo.stream.seek(0, os.SEEK_END)
        tamano = archivo.stream.tell()
        archivo.stream.seek(0)
        if tamano == 0:
            return False, "El archivo está vacío"
        
        # Intentar leerlo para validar que es un Excel válido
        try:
            df = pd.read_excel(archivo.stream, sheet_name=0)
            df = _renombrar_columnas(df)
            archivo.stream.seek(0)
            if df.empty:
                return False, "El archivo Excel está vacío"

            columnas_requeridas = set(PLANTILLA_COLUMNAS_REQUERIDAS)
            faltantes = sorted(columnas_requeridas - set(df.columns))
            if faltantes:
                return (
                    False,
                    "Faltan columnas obligatorias: "
                    + ", ".join(faltantes)
                    + ". Debe usar codigo, cedula y unidad. Fecha Inoperabilidad es opcional."
                )
        except Exception as e:
            archivo.stream.seek(0)
            return False, f"No se pudo leer el archivo: {str(e)}"
        
        file_logger.info(f"Archivo validado correctamente: {archivo.filename}")
        return True, ""
    
    except Exception as e:
        file_logger.error(f"Error validando archivo: {e}")
        return False, f"Error validando archivo: {str(e)}"

def procesar_archivo_excel(ruta_archivo):
    """
    Procesa un archivo Excel y retorna datos estructurados
    
    Args:
        ruta_archivo: Ruta del archivo a procesar
        
    Returns:
        Dictionary con los datos procesados
    """
    try:
        # Leer el archivo
        operadores = leer_operadores_excel(ruta_archivo)
        
        # Calcula estadísticas
        resultado = {
            "exitoso": True,
            "total_registros": len(operadores),
            "operadores": operadores,
            "estadisticas": {
                "total": len(operadores),
                "unidades": len(set(op.get("unidad", "") for op in operadores if op.get("unidad")))
            }
        }
        
        file_logger.info(f"Archivo procesado: {len(operadores)} registros")
        return resultado
    
    except Exception as e:
        file_logger.error(f"Error procesando archivo: {e}")
        return {
            "exitoso": False,
            "error": str(e),
            "operadores": []
        }


def generar_plantilla_excel():
    """Genera una plantilla base para cargar operadores."""
    ejemplos = [
        {
            "codigo_operador": "OP-001",
            "cedula": "12345678",
            "fecha_inoperabilidad": "",
            "unidad": "Unidad Norte",
        },
        {
            "codigo_operador": "OP-002",
            "cedula": "87654321",
            "fecha_inoperabilidad": "2026-04-06",
            "unidad": "Unidad Norte",
        },
    ]

    df = pd.DataFrame(ejemplos, columns=PLANTILLA_COLUMNAS)
    df = df.rename(
        columns={
            "codigo_operador": "Codigo",
            "cedula": "Cedula",
            "fecha_inoperabilidad": "Fecha Inoperabilidad (opcional)",
            "unidad": "Unidad",
        }
    )
    df = df[PLANTILLA_COLUMNAS_EXPORT]
    ayuda = pd.DataFrame(
        [
            {"campo": "codigo", "obligatorio": "Si", "descripcion": "Codigo del operador"},
            {"campo": "cedula", "obligatorio": "Si", "descripcion": "Cedula del operador"},
            {"campo": "unidad", "obligatorio": "Si", "descripcion": "Unidad asociada en la plantilla"},
            {"campo": "fecha inoperabilidad", "obligatorio": "No", "descripcion": "Fecha en formato AAAA-MM-DD, si aplica"},
        ]
    )
    salida = BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="operadores")
        ayuda.to_excel(writer, index=False, sheet_name="instrucciones")
    salida.seek(0)
    return salida