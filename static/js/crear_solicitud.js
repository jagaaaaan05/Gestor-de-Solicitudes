const crearSolicitudConfigEl = document.getElementById('crearSolicitudConfig');
const canSubmit = ((crearSolicitudConfigEl && crearSolicitudConfigEl.dataset && crearSolicitudConfigEl.dataset.canSubmit) || '1') === '1';
const nextWeekStart = (crearSolicitudConfigEl && crearSolicitudConfigEl.dataset && crearSolicitudConfigEl.dataset.nextWeekStart) || '';
const nextWeekEnd = (crearSolicitudConfigEl && crearSolicitudConfigEl.dataset && crearSolicitudConfigEl.dataset.nextWeekEnd) || '';
const unidadInput = document.getElementById('unidad');
const fechaInput = document.getElementById('fecha_actividad');
const areaInput = document.getElementById('area');
const actividad = document.getElementById('actividad');
const lugar = document.getElementById('lugar');
const franjaInput = document.getElementById('franja');
const archivoInput = document.getElementById('archivo_excel');
const estadoDisponibilidad = document.getElementById('estadoDisponibilidad');
const modoSolicitud = document.getElementById('modo_solicitud');
const seccionArchivo = document.getElementById('seccionArchivo');
const seccionManual = document.getElementById('seccionManual');
const cantidadGeneralInput = document.getElementById('cantidad_general');
const cantidadGeneralHint = document.getElementById('cantidadGeneralHint');
const cantidadGeneralError = document.getElementById('cantidadGeneralError');
const formSolicitud = document.getElementById('formSolicitud');
const btnSubmitSolicitud = document.getElementById('btnSubmitSolicitud');
const solicitudResumen = document.getElementById('solicitudResumen');
const resumenUnidad = document.getElementById('resumenUnidad');
const resumenArea = document.getElementById('resumenArea');
const resumenFecha = document.getElementById('resumenFecha');
const resumenFranja = document.getElementById('resumenFranja');
const resumenTipo = document.getElementById('resumenTipo');
const resumenDetalle = document.getElementById('resumenDetalle');
const windowStatusPanel = document.getElementById('windowStatusPanel');
const windowStatusDetails = document.getElementById('windowStatusDetails');
const toggleWindowStatusDetailsBtn = document.getElementById('toggleWindowStatusDetails');
const formProgressText = document.getElementById('formProgressText');
const formProgressBar = document.getElementById('formProgressBar');
const sectionDatosBase = document.getElementById('sectionDatosBase');
const sectionPlaneacion = document.getElementById('sectionPlaneacion');
const sectionTipo = document.getElementById('sectionTipo');
const statusDatosBase = document.getElementById('statusDatosBase');
const statusPlaneacion = document.getElementById('statusPlaneacion');
const statusTipo = document.getElementById('statusTipo');
const statusDetalleArchivo = document.getElementById('statusDetalleArchivo');
const statusDetalleGeneral = document.getElementById('statusDetalleGeneral');
const actionErrorPanel = document.getElementById('actionErrorPanel');
const actionErrorTitle = document.getElementById('actionErrorTitle');
const actionErrorMessage = document.getElementById('actionErrorMessage');
let ultimaDisponibilidad = null;
let unidadesPermitidas = []; // Unidades que el usuario puede seleccionar
let allUnidadesDisponibles = false; // Si el usuario tiene acceso a todas las unidades

function showActionError(title, message, nextStep = '') {
  if (actionErrorPanel && actionErrorTitle && actionErrorMessage) {
    actionErrorTitle.textContent = title || 'No se pudo completar la accion';
    const stepText = nextStep ? ` Siguiente paso: ${nextStep}` : '';
    actionErrorMessage.textContent = `${message || 'Ocurrio un error inesperado.'}${stepText}`;
    actionErrorPanel.classList.remove('d-none');
    actionErrorPanel.scrollIntoView({ behavior: 'smooth', block: 'center' });
    return;
  }

  if (typeof window.showAppError === 'function') {
    window.showAppError({ title, message });
    return;
  }

  alert(`${title}: ${message}`);
}

function showCatalogActionError(errorCode, fallbackTitle, fallbackMessage) {
  if (typeof window.resolveAppError === 'function') {
    const resolved = window.resolveAppError({
      errorCode,
      defaultMessage: fallbackMessage
    });
    const step = Array.isArray(resolved.nextSteps) && resolved.nextSteps.length ? resolved.nextSteps[0] : '';
    showActionError(resolved.title || fallbackTitle, resolved.message || fallbackMessage, step);
    return;
  }
  showActionError(fallbackTitle, fallbackMessage);
}

function hideActionError() {
  actionErrorPanel?.classList.add('d-none');
}

/**
 * Cargar y filtrar unidades según los permisos del usuario actual
 */
async function cargarYFiltrarUnidades() {
  if (!unidadInput) return;

  try {
    const response = await fetch('/solicitud/api/unidades-permitidas');
    const json = await response.json();
    
    if (!json.data) {
      console.warn('No se obtuvieron datos de unidades permitidas');
      return;
    }

    const data = json.data;
    allUnidadesDisponibles = data.all_units === true;
    unidadesPermitidas = data.unidades || [];

    // Si el usuario tiene acceso limitado, filtrar las opciones
    if (!allUnidadesDisponibles && unidadesPermitidas.length > 0) {
      const opciones = unidadInput.querySelectorAll('option');
      const opcionesAFiltrar = new Set(unidadesPermitidas.map(u => u.toLowerCase().trim()));

      opciones.forEach(opt => {
        if (opt.value === '') return; // Mantener la opción vacía
        const esPermitida = opcionesAFiltrar.has(opt.value.toLowerCase().trim());
        opt.disabled = !esPermitida;
        
        // Agregar indicador visual
        if (!esPermitida) {
          opt.title = 'No tienes permiso para usar esta unidad';
        }
      });

      // Agregar informacion visual sobre las restricciones
      agregarNotificacionUnidadesRestringidas(unidadesPermitidas);
    } else if (!allUnidadesDisponibles && unidadesPermitidas.length === 0) {
      // Sin ninguna unidad asignada: bloquear completamente el campo
      unidadInput.disabled = true;
      unidadInput.title = 'No tienes ninguna unidad asignada';
      if (btnSubmitSolicitud) btnSubmitSolicitud.disabled = true;
      agregarAlertaSinUnidades();
    }
  } catch (error) {
    console.error('Error cargando unidades permitidas:', error);
    showActionError(
      'No fue posible validar unidades',
      'No se pudieron cargar tus unidades autorizadas. Intenta recargar la pagina o contacta a soporte.'
    );
  }
}

/**
 * Alerta cuando el usuario no tiene ninguna unidad permitida
 */
function agregarAlertaSinUnidades() {
  const sectionDatos = document.getElementById('sectionDatosBase');
  if (!sectionDatos) return;

  // No agregar si ya existe
  if (document.getElementById('sinUnidadesBanner')) return;

  const banner = document.createElement('div');
  banner.id = 'sinUnidadesBanner';
  banner.className = 'alert alert-danger alert-dismissible fade show mb-3';
  banner.setAttribute('role', 'alert');
  banner.innerHTML = `
    <i class="bi bi-exclamation-triangle me-2"></i>
    <strong>Acceso restringido:</strong> No tienes ninguna unidad asignada. Contacta al administrador para solicitar acceso.
    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Cerrar"></button>
  `;
  
  sectionDatos.insertAdjacentElement('afterend', banner);
}



function initializeWindowStatusPanel() {
  if (!windowStatusPanel || !windowStatusDetails || !toggleWindowStatusDetailsBtn) return;

  const isOpen = (windowStatusPanel.dataset.windowOpen || '0') === '1';
  const storageKey = 'solicitudWindowPanelExpanded';

  // En cerrado iniciamos compacto por defecto para ocupar menos espacio.
  let isExpanded = isOpen;
  try {
    const persisted = window.localStorage.getItem(storageKey);
    if (persisted === '1') isExpanded = true;
    if (persisted === '0') isExpanded = false;
  } catch (error) {
    // Ignore storage access issues and keep defaults.
  }

  if (!isOpen) {
    toggleWindowStatusDetailsBtn.classList.remove('d-none');
  }

  const applyState = (expanded) => {
    windowStatusPanel.classList.toggle('is-compact', !expanded);
    windowStatusDetails.setAttribute('aria-hidden', expanded ? 'false' : 'true');
    toggleWindowStatusDetailsBtn.setAttribute('aria-expanded', expanded ? 'true' : 'false');
    toggleWindowStatusDetailsBtn.textContent = expanded ? 'Compactar' : 'Ver detalle';
  };

  applyState(isExpanded);

  toggleWindowStatusDetailsBtn.addEventListener('click', () => {
    const currentlyExpanded = toggleWindowStatusDetailsBtn.getAttribute('aria-expanded') === 'true';
    const nextExpanded = !currentlyExpanded;
    applyState(nextExpanded);
    try {
      window.localStorage.setItem(storageKey, nextExpanded ? '1' : '0');
    } catch (error) {
      // Ignore storage access issues.
    }
  });
}

function updateSectionStatus(sectionEl, statusEl, complete) {
  if (!sectionEl || !statusEl) return;
  sectionEl.classList.toggle('is-complete', !!complete);
  statusEl.classList.toggle('is-complete', !!complete);
  statusEl.classList.toggle('is-pending', !complete);
  statusEl.textContent = complete ? 'Completa' : 'Pendiente';
}

function focusField(el) {
  if (!el || typeof el.focus !== 'function') return;
  try {
    el.focus({ preventScroll: false });
  } catch (error) {
    el.focus();
  }
}

function formatFecha(isoStr) {
  if (!isoStr || isoStr.length < 10) return isoStr || '—';
  const [y, m, d] = isoStr.split('-');
  return `${d}/${m}/${y}`;
}

function updateSolicitudResumen() {
  if (!solicitudResumen) return;

  const unidadVal = unidadInput?.value || '';
  const areaVal = areaInput?.value || '';
  const fechaVal = fechaInput?.value || '';
  const franjaVal = franjaInput?.value || '';
  const modoVal = modoSolicitud?.value || '';

  const hayDatos = unidadVal || areaVal || fechaVal || franjaVal;

  if (!hayDatos) {
    solicitudResumen.classList.add('d-none');
    return;
  }

  solicitudResumen.classList.remove('d-none');

  if (resumenUnidad) resumenUnidad.textContent = unidadVal || '—';
  if (resumenArea) resumenArea.textContent = areaVal || '—';
  if (resumenFecha) resumenFecha.textContent = formatFecha(fechaVal) || '—';

  const franjaLabel = franjaVal.split('|')[0] || franjaVal;
  if (resumenFranja) resumenFranja.textContent = franjaLabel || '—';

  if (resumenTipo) {
    resumenTipo.textContent = modoVal === 'general'
      ? 'Cupos generales'
      : modoVal === 'archivo' ? 'Archivo de usuarios' : '—';
  }

  if (resumenDetalle) {
    if (modoVal === 'general') {
      const cant = cantidadGeneralInput?.value;
      resumenDetalle.textContent = cant ? `${cant} trabajador(es)` : '—';
    } else if (modoVal === 'archivo') {
      const archivo = archivoInput?.files?.[0];
      resumenDetalle.textContent = archivo ? archivo.name : '—';
    } else {
      resumenDetalle.textContent = '—';
    }
  }
}

function isDetalleArchivoCompleto() {
  return !!(archivoInput?.files && archivoInput.files.length > 0);
}

function isDetalleGeneralCompleto() {
  const cantidad = parseInt(cantidadGeneralInput?.value || '0', 10);
  if (!Number.isInteger(cantidad) || cantidad <= 0) return false;
  const cuposDisponibles = Number(ultimaDisponibilidad?.cupos_disponibles);
  if (!Number.isNaN(cuposDisponibles) && cantidad > cuposDisponibles) return false;
  return true;
}

function updateFormProgress() {
  const datosBaseOk = !!(unidadInput?.value && areaInput?.value && actividad?.value && lugar?.value);
  const planeacionOk = !!(fechaInput?.value && franjaInput?.value);
  const tipoOk = !!(modoSolicitud?.value);
  const archivoMode = modoSolicitud?.value === 'archivo';
  const detalleOk = archivoMode ? isDetalleArchivoCompleto() : isDetalleGeneralCompleto();

  updateSectionStatus(sectionDatosBase, statusDatosBase, datosBaseOk);
  updateSectionStatus(sectionPlaneacion, statusPlaneacion, planeacionOk);
  updateSectionStatus(sectionTipo, statusTipo, tipoOk);

  if (archivoMode) {
    updateSectionStatus(seccionArchivo, statusDetalleArchivo, detalleOk);
    if (seccionManual) seccionManual.classList.remove('is-complete');
    if (statusDetalleGeneral) {
      statusDetalleGeneral.classList.remove('is-complete');
      statusDetalleGeneral.classList.add('is-pending');
      statusDetalleGeneral.textContent = 'Pendiente';
    }
  } else {
    updateSectionStatus(seccionManual, statusDetalleGeneral, detalleOk);
    if (seccionArchivo) seccionArchivo.classList.remove('is-complete');
    if (statusDetalleArchivo) {
      statusDetalleArchivo.classList.remove('is-complete');
      statusDetalleArchivo.classList.add('is-pending');
      statusDetalleArchivo.textContent = 'Pendiente';
    }
  }

  const completed = [datosBaseOk, planeacionOk, tipoOk, detalleOk].filter(Boolean).length;
  const total = 4;
  const pct = Math.round((completed / total) * 100);

  if (formProgressText) {
    formProgressText.textContent = `${completed} de ${total} secciones completas`;
  }
  if (formProgressBar) {
    formProgressBar.style.width = `${pct}%`;
    formProgressBar.setAttribute('aria-valuenow', String(pct));
  }
}

function updateSubmitStateFromCantidad() {
  if (!btnSubmitSolicitud || !modoSolicitud || modoSolicitud.value !== 'general') return;

  const cantidad = parseInt(cantidadGeneralInput?.value || '0', 10);
  const cuposDisponibles = Number(ultimaDisponibilidad?.cupos_disponibles);
  const hasCap = !Number.isNaN(cuposDisponibles);

  if (cantidadGeneralError) {
    cantidadGeneralError.classList.add('d-none');
    cantidadGeneralError.textContent = '';
  }
  cantidadGeneralInput?.classList.remove('is-invalid');

  let deshabilitar = false;

  if (!Number.isInteger(cantidad) || cantidad <= 0) {
    deshabilitar = true;
  } else if (hasCap && cantidad > cuposDisponibles) {
    deshabilitar = true;
    if (cantidadGeneralError) {
      cantidadGeneralError.textContent = `La cantidad (${cantidad}) supera el maximo disponible (${cuposDisponibles}) para la seleccion actual.`;
      cantidadGeneralError.classList.remove('d-none');
    }
    cantidadGeneralInput?.classList.add('is-invalid');
  }

  btnSubmitSolicitud.disabled = deshabilitar;
  updateFormProgress();
}

function renderCantidadHint() {
  if (!cantidadGeneralHint) return;
  const cuposDisponibles = Number(ultimaDisponibilidad?.cupos_disponibles);
  if (Number.isNaN(cuposDisponibles)) {
    cantidadGeneralHint.textContent = 'Selecciona unidad, fecha, area y franja para ver el maximo disponible.';
    return;
  }
  cantidadGeneralHint.textContent = `Maximo disponible para la seleccion actual: ${cuposDisponibles} trabajador(es).`;
}

function renderDisponibilidad(data) {
  if (!estadoDisponibilidad) return;
  ultimaDisponibilidad = data || null;
  let clase = 'is-success';
  let titulo = 'Disponible';
  if (!data.configurado || data.cupos_disponibles <= 0) {
    clase = 'is-danger';
    titulo = 'Sin disponibilidad';
  } else if (data.cupos_disponibles < 10) {
    clase = 'is-warning';
    titulo = 'Disponibilidad baja';
  }

  const fuente = data.fuente === 'matriz_publicada'
    ? 'Matriz de cupos publicada de la semana actual'
    : 'Matriz no publicada';

  estadoDisponibilidad.className = `availability-shell ${clase}`;
  estadoDisponibilidad.innerHTML = `
    <div class="d-flex justify-content-between align-items-start mb-3 gap-2">
      <div>
        <div class="availability-value">${data.cupos_disponibles ?? 0}</div>
        <div class="fw-semibold">${titulo}</div>
      </div>
      <span class="tag-soft">${data.fuente || 'sin_configuracion'}</span>
    </div>
    <div class="small mb-2"><strong>Fuente:</strong> ${fuente}</div>
    <div class="small mb-1"><strong>Area seleccionada:</strong> ${data.area_disponibles ?? 'n/a'}</div>
    <div class="small mb-1"><strong>Franja seleccionada:</strong> ${data.franja_disponibles ?? 'n/a'}</div>
    <div class="small text-muted mt-2">Si la matriz no esta publicada, la solicitud se bloqueara.</div>
  `;

  renderCantidadHint();
  updateSubmitStateFromCantidad();
  updateFormProgress();
}

async function consultarDisponibilidad() {
  if (!unidadInput || !fechaInput || !estadoDisponibilidad) return;
  const unidad = unidadInput.value;
  const fecha = fechaInput.value;

  if (!unidad || !fecha) {
    ultimaDisponibilidad = null;
    renderCantidadHint();
    updateSubmitStateFromCantidad();
    estadoDisponibilidad.className = 'availability-shell';
    estadoDisponibilidad.innerHTML = '<div class="text-muted">Selecciona unidad y fecha para consultar disponibilidad.</div>';
    return;
  }

  const area = areaInput.value || '';
  const franja = franjaInput.value || '';

  try {
    estadoDisponibilidad.className = 'availability-shell is-loading';
    estadoDisponibilidad.innerHTML = '<div class="text-muted">Consultando disponibilidad...</div>';
    const response = await fetch(`/solicitud/api/disponibilidad?unidad=${encodeURIComponent(unidad)}&fecha=${encodeURIComponent(fecha)}&area=${encodeURIComponent(area)}&franja=${encodeURIComponent(franja)}`);
    const json = await response.json();

    if (!response.ok || json.status === 'error' || json.status === 'validation_error') {
      const msg = json.message || 'No fue posible consultar disponibilidad.';
      const code = json.error_code ? `Código: ${json.error_code}` : '';
      const req = json.request_id ? `Request ID: ${json.request_id}` : '';
      if (typeof window.resolveAppError === 'function') {
        const resolved = window.resolveAppError({
          errorCode: json.error_code,
          message: json.message,
          requestId: json.request_id,
          defaultMessage: 'No fue posible validar cupos para la selección actual.'
        });
        const step = Array.isArray(resolved.nextSteps) && resolved.nextSteps.length ? resolved.nextSteps[0] : '';
        showActionError(resolved.title, resolved.message, step);
      } else {
        showActionError('Fallo al validar cupos', msg);
      }
      estadoDisponibilidad.className = 'availability-shell is-danger';
      estadoDisponibilidad.innerHTML = `
        <div class="fw-semibold mb-2">No fue posible consultar la disponibilidad.</div>
        <div class="small text-muted">${msg}</div>
        <div class="small text-muted mt-1">${code}${code && req ? ' · ' : ''}${req}</div>
      `;
      return;
    }

    const data = json.data || {};
    renderDisponibilidad(data);
  } catch (error) {
    ultimaDisponibilidad = null;
    renderCantidadHint();
    updateSubmitStateFromCantidad();
    showActionError('Error de conectividad', 'No fue posible consultar cupos en este momento. Intenta nuevamente.');
    estadoDisponibilidad.className = 'availability-shell is-danger';
    estadoDisponibilidad.innerHTML = '<div class="fw-semibold mb-2">No fue posible consultar la disponibilidad.</div><div class="small text-muted">Intenta nuevamente en unos segundos.</div>';
  }
}

function aplicarRestriccionFechasProximaSemana() {
  if (!fechaInput) return;

  if (nextWeekStart && nextWeekEnd) {
    fechaInput.min = nextWeekStart;
    fechaInput.max = nextWeekEnd;
    return;
  }

  // Fallback: proxima semana natural (lunes a domingo).
  const hoy = new Date();
  const weekday = (hoy.getDay() + 6) % 7;
  const inicioProxima = new Date(hoy);
  inicioProxima.setDate(hoy.getDate() + (7 - weekday));
  const finProxima = new Date(inicioProxima);
  finProxima.setDate(inicioProxima.getDate() + 6);

  fechaInput.min = inicioProxima.toISOString().slice(0, 10);
  fechaInput.max = finProxima.toISOString().slice(0, 10);
}

function alternarModoSolicitud() {
  if (!modoSolicitud || !seccionManual || !seccionArchivo || !archivoInput) return;
  const manual = modoSolicitud.value === 'general';
  seccionManual.classList.toggle('d-none', !manual);
  seccionArchivo.classList.toggle('d-none', manual);
  archivoInput.required = !manual;
  if (cantidadGeneralInput) {
    cantidadGeneralInput.required = manual;
    if (!manual) {
      cantidadGeneralInput.value = '';
      cantidadGeneralInput.classList.remove('is-invalid');
    }
  }

  if (cantidadGeneralError) {
    cantidadGeneralError.classList.add('d-none');
    cantidadGeneralError.textContent = '';
  }

  if (btnSubmitSolicitud && canSubmit) {
    btnSubmitSolicitud.disabled = false;
  }

  if (manual) {
    renderCantidadHint();
    updateSubmitStateFromCantidad();
  }

  updateFormProgress();
}

unidadInput?.addEventListener('change', () => { consultarDisponibilidad(); updateSolicitudResumen(); });
fechaInput?.addEventListener('change', () => { consultarDisponibilidad(); updateSolicitudResumen(); });
areaInput?.addEventListener('change', () => { consultarDisponibilidad(); updateSolicitudResumen(); });
actividad?.addEventListener('change', updateFormProgress);
lugar?.addEventListener('change', updateFormProgress);
franjaInput?.addEventListener('change', () => { consultarDisponibilidad(); updateSolicitudResumen(); });
modoSolicitud?.addEventListener('change', () => { alternarModoSolicitud(); updateSolicitudResumen(); });
cantidadGeneralInput?.addEventListener('input', () => { updateSubmitStateFromCantidad(); updateSolicitudResumen(); });
archivoInput?.addEventListener('change', () => { updateFormProgress(); updateSolicitudResumen(); });
document.addEventListener('DOMContentLoaded', cargarYFiltrarUnidades);
document.addEventListener('DOMContentLoaded', consultarDisponibilidad);
document.addEventListener('DOMContentLoaded', aplicarRestriccionFechasProximaSemana);
document.addEventListener('DOMContentLoaded', alternarModoSolicitud);
document.addEventListener('DOMContentLoaded', renderCantidadHint);
document.addEventListener('DOMContentLoaded', initializeWindowStatusPanel);
document.addEventListener('DOMContentLoaded', updateFormProgress);
document.addEventListener('DOMContentLoaded', updateSolicitudResumen);

formSolicitud?.addEventListener('submit', function(e) {
  hideActionError();

  if (!canSubmit) {
    e.preventDefault();
    showActionError('Ventana cerrada', 'La ventana de solicitudes esta cerrada. Contacta a ADMIN_MASTER.');
    return false;
  }

  if (!fechaInput.value) {
    e.preventDefault();
    focusField(fechaInput);
    showActionError('Falta información', 'Por favor selecciona la fecha de la actividad.');
    return false;
  }

  const minFecha = fechaInput.min;
  const maxFecha = fechaInput.max;
  const fechaSeleccionada = fechaInput.value;
  if (minFecha && maxFecha && (fechaSeleccionada < minFecha || fechaSeleccionada > maxFecha)) {
    e.preventDefault();
    focusField(fechaInput);
    showActionError('Fecha fuera de ventana', 'Solo se permiten solicitudes para la proxima semana operativa.');
    return false;
  }

  if (modoSolicitud.value === 'archivo') {
    if (!archivoInput.files || archivoInput.files.length === 0) {
      e.preventDefault();
      focusField(archivoInput);
      showCatalogActionError('EXCEL_FILE_REQUIRED', 'Archivo requerido', 'Por favor selecciona un archivo Excel.');
      return false;
    }

    const extension = archivoInput.files[0].name.split('.').pop().toLowerCase();
    if (!['xlsx', 'xls'].includes(extension)) {
      e.preventDefault();
      focusField(archivoInput);
      showCatalogActionError('EXCEL_INVALID_EXTENSION', 'Formato invalido', 'El archivo debe ser .xlsx o .xls.');
      return false;
    }

    if (archivoInput.files[0].size > 16 * 1024 * 1024) {
      e.preventDefault();
      focusField(archivoInput);
      showCatalogActionError('EXCEL_FILE_TOO_LARGE', 'Archivo demasiado grande', 'El archivo no debe exceder 16MB.');
      return false;
    }
  } else {
    const cantidad = parseInt(cantidadGeneralInput?.value || '0', 10);
    if (!Number.isInteger(cantidad) || cantidad <= 0) {
      e.preventDefault();
      focusField(cantidadGeneralInput);
      showActionError('Cantidad invalida', 'Debe indicar una cantidad valida de trabajadores para solicitud general.');
      return false;
    }

    const cuposDisponibles = Number(ultimaDisponibilidad?.cupos_disponibles);
    if (!Number.isNaN(cuposDisponibles) && cantidad > cuposDisponibles) {
      e.preventDefault();
      focusField(cantidadGeneralInput);
      showActionError(
        'Cupos insuficientes para la franja',
        `La cantidad solicitada (${cantidad}) supera los cupos disponibles (${cuposDisponibles}) para la fecha y franja seleccionadas.`
      );
      return false;
    }
  }
});
