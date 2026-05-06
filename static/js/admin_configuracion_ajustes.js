// =============================================================================
// admin_configuracion_ajustes.js
// Módulo para gestión de Ventana de Solicitudes
// =============================================================================

// Usar funciones centralizadas desde admin_configuracion_base.js
const { byId, escapeHtml, getCsrfToken, showUiError, showUiSuccess, fetchJson } = window.AdminConfigCommon;

let solicitudVentana = null;
let solicitudPreviewHandlersBound = false;
const diasSemana = [
  { id: 1, nombre: 'Lunes' }, { id: 2, nombre: 'Martes' }, { id: 3, nombre: 'Miercoles' },
  { id: 4, nombre: 'Jueves' }, { id: 5, nombre: 'Viernes' }, { id: 6, nombre: 'Sabado' }, { id: 7, nombre: 'Domingo' }
];

// ===== VENTANA DE SOLICITUDES FUNCTIONS =====

function renderDiasSemanaSelects() {
  const inicio = byId('solDiaInicio');
  const fin = byId('solDiaFin');
  if (!inicio || !fin) return;

  const opts = diasSemana.map(d => `<option value="${d.id}">${d.id} - ${d.nombre}</option>`).join('');
  inicio.innerHTML = opts;
  fin.innerHTML = opts;
}

function diaNombreById(id) {
  const dia = diasSemana.find((d) => Number(d.id) === Number(id));
  return dia ? dia.nombre : `Dia ${id}`;
}

function formatFechaLatam(isoDate) {
  if (!isoDate || typeof isoDate !== 'string' || !isoDate.includes('-')) return isoDate || '';
  const [yyyy, mm, dd] = isoDate.split('-');
  return `${dd}/${mm}/${yyyy}`;
}

function renderResumenVentanaSolicitud(windowData = solicitudVentana, options = {}) {
  const resumen = byId('solVentanaResumen');
  if (!resumen) return;
  const isDraft = !!options.isDraft;

  if (!windowData) {
    resumen.className = 'alert alert-secondary py-2 px-3 mt-3 mb-0';
    resumen.innerHTML = '<span class="badge text-bg-secondary me-2">Sin datos</span> Ventana actual sin configuracion cargada.';
    return;
  }

  const dIni = diaNombreById(windowData.dia_inicio || 1);
  const dFin = diaNombreById(windowData.dia_fin || 7);
  const hIni = windowData.hora_inicio || '00:00';
  const hFin = windowData.hora_fin || '23:59';
  const enabled = !!windowData.habilitado;
  const cierreFecha = windowData.fecha_cierre;
  const badgeEstado = enabled
    ? '<span class="badge text-bg-success me-2">Activa</span>'
    : '<span class="badge text-bg-danger me-2">Cerrada</span>';
  const badgeDraft = isDraft ? '<span class="badge text-bg-primary me-2">Borrador</span>' : '';

  const detallePrincipal = `Ventana actual: de ${dIni} ${hIni} a ${dFin} ${hFin} (hora Bogota)`;
  const detalleFecha = cierreFecha ? ` <span class="ms-2">Cierre por fecha: ${formatFechaLatam(cierreFecha)}</span>` : '';

  resumen.className = `alert ${enabled ? 'alert-info' : 'alert-warning'} py-2 px-3 mt-3 mb-0`;
  resumen.innerHTML = `${badgeEstado}${badgeDraft}${detallePrincipal}${detalleFecha}`;
}

function getSolicitudVentanaFromForm() {
  const dia_inicio = parseInt(byId('solDiaInicio')?.value || '', 10);
  const dia_fin = parseInt(byId('solDiaFin')?.value || '', 10);

  return {
    dia_inicio: Number.isFinite(dia_inicio) ? dia_inicio : 1,
    dia_fin: Number.isFinite(dia_fin) ? dia_fin : 7,
    hora_inicio: (byId('solHoraInicio')?.value || '00:00').trim(),
    hora_fin: (byId('solHoraFin')?.value || '23:59').trim(),
    habilitado: !!byId('solHabilitado')?.checked,
    fecha_cierre: byId('solFechaCierre')?.value || null
  };
}

function updateSolicitudVentanaPreview(isDraft = true) {
  renderResumenVentanaSolicitud(getSolicitudVentanaFromForm(), { isDraft });
}

function attachSolicitudVentanaPreviewHandlers() {
  if (solicitudPreviewHandlersBound) return;
  solicitudPreviewHandlersBound = true;

  ['solDiaInicio', 'solDiaFin', 'solHoraInicio', 'solHoraFin', 'solHabilitado', 'solFechaCierre'].forEach((id) => {
    const el = byId(id);
    if (!el) return;
    el.addEventListener('input', () => updateSolicitudVentanaPreview(true));
    el.addEventListener('change', () => updateSolicitudVentanaPreview(true));
  });
}

function renderSolicitudVentana() {
  const inicio = byId('solDiaInicio');
  const fin = byId('solDiaFin');
  const horaInicio = byId('solHoraInicio');
  const horaFin = byId('solHoraFin');
  const habilitado = byId('solHabilitado');
  const fechaCierre = byId('solFechaCierre');

  if (!solicitudVentana) {
    if (inicio) inicio.value = '1';
    if (fin) fin.value = '7';
    if (horaInicio) horaInicio.value = '00:00';
    if (horaFin) horaFin.value = '23:59';
    if (habilitado) habilitado.checked = true;
    if (fechaCierre) fechaCierre.value = '';
    renderResumenVentanaSolicitud();
    return;
  }

  if (inicio) inicio.value = String(solicitudVentana.dia_inicio || 1);
  if (fin) fin.value = String(solicitudVentana.dia_fin || 7);
  if (horaInicio) horaInicio.value = solicitudVentana.hora_inicio || '00:00';
  if (horaFin) horaFin.value = solicitudVentana.hora_fin || '23:59';
  if (habilitado) habilitado.checked = !!solicitudVentana.habilitado;
  if (fechaCierre) fechaCierre.value = solicitudVentana.fecha_cierre || '';
  renderResumenVentanaSolicitud(solicitudVentana, { isDraft: false });
}

// ===== EVENT HANDLERS =====

// Cargar datos iniciales
async function cargarDatos() {
  try {
    const w = await fetchJson('/admin/api/solicitud-ventana');
    solicitudVentana = w.data || null;
  } catch (e) {
    solicitudVentana = null;
  }
  renderDiasSemanaSelects();
  renderSolicitudVentana();
}

// Botón Guardar Ventana
if (byId('btnGuardarVentanaSolicitud')) {
  byId('btnGuardarVentanaSolicitud').addEventListener('click', async () => {
    const saveBtn = byId('btnGuardarVentanaSolicitud');
    const dia_inicio = parseInt(byId('solDiaInicio').value, 10);
    const dia_fin = parseInt(byId('solDiaFin').value, 10);
    const hora_inicio = (byId('solHoraInicio')?.value || '00:00').trim();
    const hora_fin = (byId('solHoraFin')?.value || '23:59').trim();
    const habilitado = byId('solHabilitado').checked;
    const fecha_cierre = byId('solFechaCierre').value || null;

    if (!hora_inicio || !hora_fin) {
      showUiError('Validacion', 'Debes definir hora de apertura y hora de cierre.');
      return;
    }

    if (!Number.isFinite(dia_inicio) || dia_inicio < 1 || dia_inicio > 7 || !Number.isFinite(dia_fin) || dia_fin < 1 || dia_fin > 7) {
      showUiError('Validacion', 'Selecciona un dia de inicio y un dia de cierre validos (1 a 7).');
      return;
    }

    if (dia_inicio === dia_fin && hora_inicio >= hora_fin) {
      showUiError('Validacion', 'Si inicio y cierre son el mismo dia, la hora de cierre debe ser mayor a la hora de apertura.');
      return;
    }

    if (saveBtn) saveBtn.disabled = true;
    try {
      await fetchJson('/admin/api/solicitud-ventana', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dia_inicio, dia_fin, hora_inicio, hora_fin, habilitado, fecha_cierre })
      });
      await cargarDatos();
      showUiSuccess('Ventana de solicitudes actualizada.');
    } catch (error) {
      showUiError(
        'Error guardando ventana',
        error.message || 'No fue posible guardar la ventana de solicitudes.',
        [error.errorCode ? `Codigo: ${error.errorCode}` : '', error.requestId ? `Request ID: ${error.requestId}` : ''].filter(Boolean).join(' · ')
      );
    } finally {
      if (saveBtn) saveBtn.disabled = false;
    }
  });
}

// Botón Limpiar Fecha de Cierre
if (byId('btnLimpiarFechaCierre')) {
  byId('btnLimpiarFechaCierre').addEventListener('click', () => {
    const fechaCierre = byId('solFechaCierre');
    if (fechaCierre) {
      fechaCierre.value = '';
      updateSolicitudVentanaPreview(true);
    }
  });
}

// ===== INICIALIZACIÓN =====

document.addEventListener('DOMContentLoaded', async () => {
  try {
    await cargarDatos();
    attachSolicitudVentanaPreviewHandlers();
  } catch (e) {
    showUiError('Error cargando ajustes', 'No fue posible cargar la pagina de ajustes.', e.message);
  }
});
