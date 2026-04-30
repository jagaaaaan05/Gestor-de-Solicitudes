(function() {
  const CATALOG = {
    DISPONIBILIDAD_UNIDAD_REQUERIDA: {
      title: 'Falta seleccionar unidad',
      message: 'Debes seleccionar una unidad funcional antes de consultar o registrar la solicitud.',
      nextSteps: [
        'Selecciona una opción en el campo Unidad.',
        'Luego vuelve a consultar disponibilidad o registra la solicitud.'
      ]
    },
    DISPONIBILIDAD_FECHA_REQUERIDA: {
      title: 'Falta seleccionar fecha',
      message: 'Debes seleccionar la fecha de actividad para validar cupos.',
      nextSteps: [
        'Elige la fecha en el campo Fecha de la actividad.',
        'Verifica que esté dentro de la semana permitida.'
      ]
    },
    DISPONIBILIDAD_FRANJA_FORMATO_INVALIDO: {
      title: 'Franja horaria inválida',
      message: 'La franja seleccionada no es válida. Vuelve a seleccionarla desde la lista.',
      nextSteps: [
        'Abre el selector de Franja horaria.',
        'Selecciona de nuevo una franja válida de la lista.'
      ]
    },
    DISPONIBILIDAD_REQUIERE_FRANJA_PARA_AREA: {
      title: 'Se requiere franja horaria',
      message: 'Para validar cupos por área, debes seleccionar también una franja horaria.',
      nextSteps: [
        'Primero elige una franja horaria.',
        'Luego repite la validación de cupos para esa área.'
      ]
    },
    LOGIN_IDENTIFIER_REQUIRED: {
      title: 'Falta usuario o correo',
      message: 'Debes ingresar tu usuario o correo corporativo para iniciar sesión.',
      nextSteps: [
        'Escribe tu usuario o correo en el campo correspondiente.',
        'Luego vuelve a pulsar Entrar al sistema.'
      ]
    },
    LOGIN_PASSWORD_REQUIRED: {
      title: 'Falta contraseña',
      message: 'Debes ingresar tu contraseña para iniciar sesión.',
      nextSteps: [
        'Completa el campo Contraseña.',
        'Intenta nuevamente el inicio de sesión.'
      ]
    },
    LOGIN_CREDENTIALS_INVALID: {
      title: 'Credenciales incorrectas',
      message: 'El usuario/correo o la contraseña no coinciden.',
      nextSteps: [
        'Verifica que el usuario/correo esté bien escrito.',
        'Confirma que la contraseña sea correcta y vuelve a intentar.'
      ]
    },
    LOGIN_LOCKED_TEMPORARILY: {
      title: 'Cuenta temporalmente bloqueada',
      message: 'Hubo demasiados intentos fallidos. Debes esperar antes de intentar de nuevo.',
      nextSteps: [
        'Espera el tiempo indicado por el sistema.',
        'Vuelve a intentar con tus credenciales correctas.'
      ]
    },
    EXCEL_FILE_REQUIRED: {
      title: 'Archivo requerido',
      message: 'Debes seleccionar un archivo Excel para continuar.',
      nextSteps: [
        'Adjunta un archivo .xlsx o .xls.',
        'Luego vuelve a enviar la solicitud.'
      ]
    },
    EXCEL_INVALID_EXTENSION: {
      title: 'Formato de archivo no permitido',
      message: 'Solo se permiten archivos Excel con extensión .xlsx o .xls.',
      nextSteps: [
        'Corrige el archivo y usa formato .xlsx o .xls.',
        'Reintenta el envío.'
      ]
    },
    EXCEL_FILE_TOO_LARGE: {
      title: 'Archivo demasiado grande',
      message: 'El archivo excede el tamaño máximo permitido (16MB).',
      nextSteps: [
        'Reduce el tamaño del archivo o divídelo.',
        'Sube nuevamente un archivo menor a 16MB.'
      ]
    },
    EXCEL_CONTENT_INVALID: {
      title: 'Contenido del Excel inválido',
      message: 'El archivo no cumple las columnas o restricciones esperadas.',
      nextSteps: [
        'Descarga y usa la plantilla oficial del sistema.',
        'Corrige columnas y datos obligatorios antes de reenviar.'
      ]
    },
    MATRIZ_NOT_PUBLISHED: {
      title: 'Matriz no publicada',
      message: 'No hay una matriz de cupos publicada para validar esta operación.',
      nextSteps: [
        'Solicita al administrador publicar la matriz de la semana.',
        'Intenta nuevamente después de la publicación.'
      ]
    },
    VALIDATION_ERROR: {
      title: 'Datos incompletos o inválidos',
      message: 'Revisa los campos resaltados y vuelve a intentar.',
      nextSteps: [
        'Corrige los campos marcados como inválidos.',
        'Intenta nuevamente la operación.'
      ]
    },
    BUSINESS_RULE_VIOLATION: {
      title: 'Regla de negocio no cumplida',
      message: 'La acción no se puede completar por una regla operativa del sistema.',
      nextSteps: [
        'Revisa unidad, fecha, franja y permisos del usuario.',
        'Si persiste, contacta al administrador funcional.'
      ]
    },
    CSRF_INVALID: {
      title: 'Sesión desactualizada',
      message: 'Tu sesión cambió o expiró. Recarga la página e intenta nuevamente.',
      nextSteps: [
        'Recarga la página (Ctrl+F5).',
        'Vuelve a intentar la acción.'
      ]
    },
    INTERNAL_SERVER_ERROR: {
      title: 'Error interno del sistema',
      message: 'Ocurrió un problema interno. Intenta de nuevo en unos segundos.',
      nextSteps: [
        'Espera unos segundos y reintenta.',
        'Si continúa, comparte el Request ID con soporte.'
      ]
    }
  };

  function resolveAppError(input = {}) {
    const code = input.errorCode || input.error_code || '';
    const mapped = code ? CATALOG[code] : null;

    const title = input.title || (mapped && mapped.title) || 'Error de operación';
    const message = input.message || (mapped && mapped.message) || input.defaultMessage || 'Ocurrió un error al ejecutar la acción.';

    let details = input.details || '';
    if (!details && code) details = `Código: ${code}`;

    if (input.requestId || input.request_id) {
      const req = input.requestId || input.request_id;
      details = details ? `${details} · Request ID: ${req}` : `Request ID: ${req}`;
    }

    const nextSteps = input.nextSteps || (mapped && mapped.nextSteps) || [];

    return { title, message, details, nextSteps };
  }

  window.APP_ERROR_CATALOG = CATALOG;
  window.resolveAppError = resolveAppError;
})();
