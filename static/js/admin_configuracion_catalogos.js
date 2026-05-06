// =============================================================================
// admin_configuracion_catalogos.js
// Módulo para gestión genérica de Catálogos (Áreas, Lugares, Franjas, Unidades, Actividades)
// =============================================================================

// Usar funciones centralizadas desde admin_configuracion_base.js
const { byId, escapeHtml, getCsrfToken, showUiError, showUiSuccess, fetchJson } = window.AdminConfigCommon;

let areas = [];
let lugares = [];
let franjas = [];
let unidades = [];
let actividades = [];
let modalTextoEl = null;
let modalTexto = null;
const HORA_EN_PUNTO_RE = /^([01]?\d|2[0-3]):00$/;

// ===== MODAL MANAGEMENT =====

function initializeModal() {
  modalTextoEl = byId('modalTexto');
  if (modalTextoEl && window.bootstrap && window.bootstrap.Modal) {
    modalTexto = new bootstrap.Modal(modalTextoEl);
  }
}

function openModal(tipo, title, data = {}) {
  if (!modalTexto) {
    console.warn('Modal de texto no disponible en esta vista.');
    return;
  }
  byId('modalTextoTitle').textContent = title;
  byId('textoTipo').value = tipo;
  byId('textoId').value = data.id || '';
  byId('textoCodigo').value = data.codigo || '';
  byId('textoNombre').value = data.nombre || data.label || '';
  byId('franjaInicio').value = data.hora_inicio || '';
  byId('franjaFin').value = data.hora_fin || '';

  // Clear validation state
  ['franjaInicio', 'franjaFin'].forEach(function(id) {
    const el = byId(id);
    if (el) el.classList.remove('is-invalid');
  });
  ['franjaInicioError', 'franjaFinError'].forEach(function(id) {
    const el = byId(id);
    if (el) el.style.display = 'none';
  });

  byId('textoCodigo').parentElement.classList.toggle('d-none', tipo !== 'rol');
  byId('franjaFields').classList.toggle('d-none', tipo !== 'franja');
  modalTexto.show();
}

// ===== RENDER FUNCTIONS =====

function renderLugares() {
  const tbody = byId('tbodyLugares');
  if (!tbody) return;
  tbody.innerHTML = lugares.map(l => `
    <tr>
      <td>${escapeHtml(l.nombre)}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editLugar(${l.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delLugar(${l.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="2" class="text-muted">Sin lugares</td></tr>';
}

function renderFranjas() {
  const tbody = byId('tbodyFranjas');
  if (!tbody) return;
  tbody.innerHTML = franjas.map(f => `
    <tr>
      <td>${escapeHtml(f.label)}</td>
      <td>${escapeHtml(f.hora_inicio)} - ${escapeHtml(f.hora_fin)}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editFranja(${f.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delFranja(${f.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="3" class="text-muted">Sin franjas</td></tr>';
}

function renderAreas() {
  const tbody = byId('tbodyAreas');
  if (!tbody) return;
  tbody.innerHTML = areas.map(a => `
    <tr>
      <td>${escapeHtml(a.nombre)}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editArea(${a.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delArea(${a.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="2" class="text-muted">Sin áreas</td></tr>';
}

function renderUnidades() {
  const tbody = byId('tbodyUnidades');
  if (!tbody) return;
  tbody.innerHTML = unidades.map(u => `
    <tr>
      <td>${escapeHtml(u.nombre)}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editUnidad(${u.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delUnidad(${u.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="2" class="text-muted">Sin unidades</td></tr>';
}

function renderActividades() {
  const tbody = byId('tbodyActividades');
  if (!tbody) return;
  tbody.innerHTML = actividades.map(act => `
    <tr>
      <td>${escapeHtml(act.nombre)}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editActividad(${act.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delActividad(${act.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="2" class="text-muted">Sin actividades</td></tr>';
}

function attachTextFilter(inputId, tbodyId) {
  const input = byId(inputId);
  if (!input) return;

  input.addEventListener('input', () => {
    const query = input.value.toLowerCase();
    const tbody = byId(tbodyId);
    if (!tbody) return;

    Array.from(tbody.querySelectorAll('tr')).forEach(row => {
      const text = row.textContent.toLowerCase();
      row.style.display = text.includes(query) ? '' : 'none';
    });
  });
}

function attachSortHeaders(tableId) {
  const table = byId(tableId);
  if (!table) return;

  const headers = table.querySelectorAll('.sortable-col');
  headers.forEach(header => {
    header.addEventListener('click', () => {
      const colIndex = parseInt(header.dataset.col, 10);
      const tbody = table.querySelector('tbody');
      if (!tbody) return;

      const rows = Array.from(tbody.querySelectorAll('tr'));
      const isAsc = header.classList.contains('asc');

      rows.sort((a, b) => {
        const aVal = a.cells[colIndex]?.textContent || '';
        const bVal = b.cells[colIndex]?.textContent || '';
        return isAsc ? bVal.localeCompare(aVal) : aVal.localeCompare(bVal);
      });

      headers.forEach(h => h.classList.remove('asc', 'desc'));
      header.classList.toggle('asc', !isAsc);
      header.classList.toggle('desc', isAsc);

      rows.forEach(row => tbody.appendChild(row));
    });
  });
}

// ===== VALIDATION FUNCTIONS =====

function validateFranjaTime(inputId, errorId) {
  const input = byId(inputId);
  const errorDiv = byId(errorId);
  if (!input) return true;
  const val = input.value || '';
  const valid = !val || HORA_EN_PUNTO_RE.test(val);
  if (valid) {
    input.classList.remove('is-invalid');
    if (errorDiv) errorDiv.style.display = 'none';
  } else {
    input.classList.add('is-invalid');
    if (errorDiv) errorDiv.style.display = 'block';
  }
  return valid;
}

// ===== GLOBAL EVENT HANDLERS (Window scope) =====

window.editLugar = function(id) {
  const l = lugares.find(x => x.id === id);
  if (l) openModal('lugar', 'Editar lugar', l);
};

window.delLugar = async function(id) {
  if (!confirm('Eliminar lugar?')) return;
  try {
    await fetchJson(`/admin/api/lugares/${id}`, { method: 'DELETE' });
    await cargarCatalogos();
    showUiSuccess('Lugar eliminado.');
  } catch (e) {
    showUiError('Error eliminando lugar', e.message);
  }
};

window.editFranja = function(id) {
  const f = franjas.find(x => x.id === id);
  if (f) openModal('franja', 'Editar franja', f);
};

window.delFranja = async function(id) {
  if (!confirm('Eliminar franja?')) return;
  try {
    await fetchJson(`/admin/api/franjas/${id}`, { method: 'DELETE' });
    await cargarCatalogos();
    showUiSuccess('Franja eliminada.');
  } catch (e) {
    showUiError('Error eliminando franja', e.message);
  }
};

window.editArea = function(id) {
  const a = areas.find(x => x.id === id);
  if (a) openModal('area', 'Editar área', a);
};

window.delArea = async function(id) {
  if (!confirm('Eliminar área?')) return;
  try {
    await fetchJson(`/admin/api/areas/${id}`, { method: 'DELETE' });
    await cargarCatalogos();
    showUiSuccess('Área eliminada.');
  } catch (e) {
    showUiError('Error eliminando área', e.message);
  }
};

window.editUnidad = function(id) {
  const u = unidades.find(x => x.id === id);
  if (u) openModal('unidad', 'Editar unidad', u);
};

window.delUnidad = async function(id) {
  if (!confirm('Eliminar unidad?')) return;
  try {
    await fetchJson(`/admin/api/unidades/${id}`, { method: 'DELETE' });
    await cargarCatalogos();
    showUiSuccess('Unidad eliminada.');
  } catch (e) {
    showUiError('Error eliminando unidad', e.message);
  }
};

window.editActividad = function(id) {
  const act = actividades.find(x => x.id === id);
  if (act) openModal('actividad', 'Editar actividad', act);
};

window.delActividad = async function(id) {
  if (!confirm('Eliminar actividad?')) return;
  try {
    await fetchJson(`/admin/api/actividades/${id}`, { method: 'DELETE' });
    await cargarCatalogos();
    showUiSuccess('Actividad eliminada.');
  } catch (e) {
    showUiError('Error eliminando actividad', e.message);
  }
};

// ===== BUTTON HANDLERS =====

function attachButtonHandlers() {
  if (byId('btnNuevoLugar')) {
    byId('btnNuevoLugar').addEventListener('click', () => openModal('lugar', 'Nuevo lugar'));
  }
  if (byId('btnNuevaFranja')) {
    byId('btnNuevaFranja').addEventListener('click', () => openModal('franja', 'Nueva franja'));
  }
  if (byId('btnNuevaArea')) {
    byId('btnNuevaArea').addEventListener('click', () => openModal('area', 'Nueva área'));
  }
  if (byId('btnNuevaUnidad')) {
    byId('btnNuevaUnidad').addEventListener('click', () => openModal('unidad', 'Nueva unidad'));
  }
  if (byId('btnNuevaActividad')) {
    byId('btnNuevaActividad').addEventListener('click', () => openModal('actividad', 'Nueva actividad'));
  }
}

// ===== DATA LOADING =====

async function cargarCatalogos() {
  try {
    const [areasData, lugaresData, franjasData, unidadesData, actividadesData] = await Promise.all([
      fetchJson('/admin/api/areas').catch(() => ({ data: [] })),
      fetchJson('/admin/api/lugares').catch(() => ({ data: [] })),
      fetchJson('/admin/api/franjas').catch(() => ({ data: [] })),
      fetchJson('/admin/api/unidades').catch(() => ({ data: [] })),
      fetchJson('/admin/api/actividades').catch(() => ({ data: [] }))
    ]);

    areas = areasData.data || [];
    lugares = lugaresData.data || [];
    franjas = franjasData.data || [];
    unidades = unidadesData.data || [];
    actividades = actividadesData.data || [];

    renderAreas();
    renderLugares();
    renderFranjas();
    renderUnidades();
    renderActividades();
  } catch (e) {
    showUiError('Error cargando catálogos', e.message);
  }
}

// ===== FORM SUBMISSION =====

document.addEventListener('DOMContentLoaded', () => {
  initializeModal();

  if (byId('formTextoSimple')) {
    byId('formTextoSimple').addEventListener('submit', async (e) => {
      e.preventDefault();
      const tipo = byId('textoTipo').value;
      const id = byId('textoId').value;
      const nombre = byId('textoNombre').value.trim();
      let url = '', payload = {};

      if (tipo === 'lugar') {
        url = id ? `/admin/api/lugares/${id}` : '/admin/api/lugares';
        payload = { nombre, activo: true };
      } else if (tipo === 'franja') {
        const inicioOk = validateFranjaTime('franjaInicio', 'franjaInicioError');
        const finOk = validateFranjaTime('franjaFin', 'franjaFinError');
        if (!inicioOk || !finOk) {
          showUiError('Validación', 'La hora debe ser en punto (ej: 8:00, 10:00)');
          return;
        }
        url = id ? `/admin/api/franjas/${id}` : '/admin/api/franjas';
        payload = {
          label: nombre,
          hora_inicio: byId('franjaInicio').value,
          hora_fin: byId('franjaFin').value,
          orden: 0,
          activo: true
        };
      } else if (tipo === 'area') {
        url = id ? `/admin/api/areas/${id}` : '/admin/api/areas';
        payload = { nombre, activo: true };
      } else if (tipo === 'unidad') {
        url = id ? `/admin/api/unidades/${id}` : '/admin/api/unidades';
        payload = { nombre, activo: true };
      } else if (tipo === 'actividad') {
        url = id ? `/admin/api/actividades/${id}` : '/admin/api/actividades';
        payload = { nombre, activo: true };
      }

      try {
        await fetchJson(url, {
          method: id ? 'PUT' : 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        modalTexto?.hide();
        await cargarCatalogos();
        const accion = id ? 'actualizado' : 'creado';
        showUiSuccess(`${tipo.charAt(0).toUpperCase() + tipo.slice(1)} ${accion}.`);
      } catch (error) {
        showUiError(
          `Error guardando ${tipo}`,
          error.message || 'No fue posible guardar.',
          [error.errorCode ? `Codigo: ${error.errorCode}` : '', error.requestId ? `Request ID: ${error.requestId}` : ''].filter(Boolean).join(' · ')
        );
      }
    });
  }

  // Attach filters and sorting
  attachTextFilter('filtroLugares', 'tbodyLugares');
  attachTextFilter('filtroFranjas', 'tbodyFranjas');
  attachTextFilter('filtroAreas', 'tbodyAreas');
  attachTextFilter('filtroUnidades', 'tbodyUnidades');
  attachTextFilter('filtroActividades', 'tbodyActividades');

  attachSortHeaders('tablaLugares');
  attachSortHeaders('tablaFranjas');
  attachSortHeaders('tablaAreas');
  attachSortHeaders('tablaUnidades');
  attachSortHeaders('tablaActividades');

  // Attach button handlers
  attachButtonHandlers();

  // Load initial data
  cargarCatalogos();
});
