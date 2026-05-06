let matriz = null;
let modalPublicacionInconsistente = null;
const diasSemana = [
  { id: 1, nombre: 'Lunes' },
  { id: 2, nombre: 'Martes' },
  { id: 3, nombre: 'Miércoles' },
  { id: 4, nombre: 'Jueves' },
  { id: 5, nombre: 'Viernes' },
  { id: 6, nombre: 'Sábado' },
  { id: 7, nombre: 'Domingo' }
];

// FIX: [XSS] Added escapeHtml to sanitize all server-derived values before
// inserting them into innerHTML (unidad, publicado_at, etc.)
function escapeHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

// FIX: [timezone] mondayOfCurrentWeek() was calling toISOString() which
// returns a UTC date string.  After 19:00 Bogotá (UTC-5) this would resolve
// to the next calendar day, selecting the wrong week.  Now uses
// toLocaleDateString with the Bogotá timezone consistent with todayBogota().
function mondayOfCurrentWeek() {
  const todayStr = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Bogota' });
  const d = new Date(todayStr + 'T00:00:00');
  const day = (d.getDay() + 6) % 7; // Monday = 0
  d.setDate(d.getDate() - day);
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${mm}-${dd}`;
}

// CHANGE: [Task 2] Returns today's date in Bogotá timezone (America/Bogota = UTC-5)
function todayBogota() {
  return new Date().toLocaleDateString('en-CA', { timeZone: 'America/Bogota' });
}

// CHANGE: [Task 2] Lock or unlock matrix inputs based on cargado_fecha vs today
function applyEditLock() {
  const banner = document.getElementById('matrizReadonlyBanner');
  const saveBtn = document.getElementById('btnGuardarBorrador');
  const publishBtn = document.getElementById('btnPublicar');
  const inputs = document.querySelectorAll('.area-cupos, .franja-cupos');

  if (!matriz) return;

  const cargadoFecha = matriz.cargado_fecha || null;
  const hoy = todayBogota();
  const isLocked = cargadoFecha !== null && cargadoFecha !== hoy;

  if (isLocked) {
    if (banner) banner.classList.remove('d-none');
    inputs.forEach(function(inp) { inp.disabled = true; });
    if (saveBtn) saveBtn.disabled = true;
    if (publishBtn) publishBtn.disabled = true;
  } else {
    if (banner) banner.classList.add('d-none');
    inputs.forEach(function(inp) { inp.disabled = false; });
    if (saveBtn) saveBtn.disabled = false;
    if (publishBtn) publishBtn.disabled = false;
  }
}

// FIX: [CSRF] admin_matriz_cupos.js had its own fetchJson that never attached
// X-CSRF-Token, causing every POST/DELETE to be rejected with HTTP 400 by
// the server-side CSRF middleware.  Added token injection for all mutations.
function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute('content') : null;
}

async function fetchJson(url, options = {}) {
  if (['POST', 'PUT', 'DELETE', 'PATCH'].includes((options.method || 'GET').toUpperCase())) {
    const csrfToken = getCsrfToken();
    if (csrfToken) {
      if (!options.headers) options.headers = {};
      options.headers['X-CSRF-Token'] = csrfToken;
    }
  }
  const response = await fetch(url, options);
  const json = await response.json();
  if (!response.ok || json.status === 'error') throw new Error(json.message || 'Error de servidor');
  return json;
}

function renderTables() {
  if (!matriz) return;
  document.getElementById('estadoMatriz').textContent = `Estado: ${matriz.estado} | Publicado: ${matriz.publicado ? 'Sí' : 'No'} | Semana: ${matriz.semana_inicio}`;

  const dias = (matriz.dias && matriz.dias.length) ? matriz.dias : diasSemana;

  function renderHeader(tableId, primeraColumnaTitulo) {
    const thead = document.querySelector(`#${tableId} thead`);
    thead.innerHTML = `
      <tr>
        <th>${primeraColumnaTitulo}</th>
        ${dias.map(d => `<th class="text-center">${d.nombre}</th>`).join('')}
      </tr>
    `;
  }

  renderHeader('tablaAreas', 'Area');
  renderHeader('tablaFranjas', 'Franja');

  const tbodyA = document.querySelector('#tablaAreas tbody');
  tbodyA.innerHTML = (matriz.areas || []).map(a => `
    <tr data-id="${a.id}">
      <td>${escapeHtml(a.nombre)}</td>
      ${dias.map(d => `
        <td>
          <input type="number" class="form-control form-control-sm area-cupos text-center" data-dia="${d.id}" value="${(a.cupos_por_dia && a.cupos_por_dia[d.id]) || (a.cupos_por_dia && a.cupos_por_dia[String(d.id)]) || 0}" min="0">
        </td>
      `).join('')}
    </tr>`).join('');

  const tbodyF = document.querySelector('#tablaFranjas tbody');
  tbodyF.innerHTML = (matriz.franjas || []).map(f => `
    <tr data-id="${f.id}">
      <td>${escapeHtml(f.label)} (${escapeHtml(f.hora_inicio)}-${escapeHtml(f.hora_fin)})</td>
      ${dias.map(d => `
        <td>
          <input type="number" class="form-control form-control-sm franja-cupos text-center" data-dia="${d.id}" value="${(f.cupos_por_dia && f.cupos_por_dia[d.id]) || (f.cupos_por_dia && f.cupos_por_dia[String(d.id)]) || 0}" min="0">
        </td>
      `).join('')}
    </tr>`).join('');

  renderTotales('tablaAreas', '.area-cupos');
  renderTotales('tablaFranjas', '.franja-cupos');
  bindRecalculate();
  // CHANGE: [Task 2] Apply edit lock after table renders
  applyEditLock();
}

function renderTotales(tableId, inputSelector) {
  const table = document.getElementById(tableId);
  const tfoot = table.querySelector('tfoot');
  const dias = (matriz.dias && matriz.dias.length) ? matriz.dias : diasSemana;

  const totales = dias.map(dia => {
    let total = 0;
    table.querySelectorAll(`tbody tr ${inputSelector}[data-dia="${dia.id}"]`).forEach(input => {
      total += parseInt(input.value || '0', 10);
    });
    return total;
  });

  tfoot.innerHTML = `
    <tr class="table-light fw-semibold">
      <td>Total por dia (informativo)</td>
      ${totales.map(t => `<td class="text-center">${t}</td>`).join('')}
    </tr>
  `;
}

function bindRecalculate() {
  document.querySelectorAll('.area-cupos').forEach(input => {
    input.addEventListener('input', () => renderTotales('tablaAreas', '.area-cupos'));
  });
  document.querySelectorAll('.franja-cupos').forEach(input => {
    input.addEventListener('input', () => renderTotales('tablaFranjas', '.franja-cupos'));
  });
}

function collectPayload() {
  const dias = (matriz && matriz.dias && matriz.dias.length) ? matriz.dias : diasSemana;

  const areas = Array.from(document.querySelectorAll('#tablaAreas tbody tr')).map(tr => ({
    id: parseInt(tr.dataset.id, 10),
    cupos_por_dia: dias.reduce((acc, dia) => {
      const input = tr.querySelector(`.area-cupos[data-dia="${dia.id}"]`);
      acc[String(dia.id)] = parseInt((input && input.value) || '0', 10);
      return acc;
    }, {}),
  }));

  const franjas = Array.from(document.querySelectorAll('#tablaFranjas tbody tr')).map(tr => ({
    id: parseInt(tr.dataset.id, 10),
    cupos_por_dia: dias.reduce((acc, dia) => {
      const input = tr.querySelector(`.franja-cupos[data-dia="${dia.id}"]`);
      acc[String(dia.id)] = parseInt((input && input.value) || '0', 10);
      return acc;
    }, {}),
  }));

  return { areas, franjas };
}

function validarConsistenciaAntesPublicar() {
  const dias = (matriz && matriz.dias && matriz.dias.length) ? matriz.dias : diasSemana;
  const excedidos = [];

  dias.forEach((dia) => {
    let totalAreas = 0;
    let totalFranjas = 0;

    document.querySelectorAll(`#tablaAreas tbody .area-cupos[data-dia="${dia.id}"]`).forEach((input) => {
      totalAreas += parseInt(input.value || '0', 10);
    });
    document.querySelectorAll(`#tablaFranjas tbody .franja-cupos[data-dia="${dia.id}"]`).forEach((input) => {
      totalFranjas += parseInt(input.value || '0', 10);
    });

    if (totalFranjas > totalAreas) {
      excedidos.push(`${dia.nombre}: franjas ${totalFranjas} > areas ${totalAreas}`);
    }
  });

  if (!excedidos.length) return { ok: true, message: '', details: [] };

  return {
    ok: false,
    message: 'No se puede publicar porque las franjas superan el tope diario.',
    details: excedidos,
  };
}

function mostrarInconsistenciasPublicacion(details = []) {
  const lista = document.getElementById('listaInconsistenciasPublicacion');
  if (lista) {
    lista.innerHTML = (details || []).map((item) => `<li>${item}</li>`).join('') || '<li>Revisa los totales por dia.</li>';
  }

  if (!modalPublicacionInconsistente) {
    const modalEl = document.getElementById('modalPublicacionInconsistente');
    if (modalEl && window.bootstrap && window.bootstrap.Modal) {
      modalPublicacionInconsistente = new bootstrap.Modal(modalEl);
    }
  }

  if (modalPublicacionInconsistente) {
    modalPublicacionInconsistente.show();
    return;
  }

  alert(`No se puede publicar. ${details.join(' | ')}`);
}

async function cargarMatriz() {
  const unidad = document.getElementById('unidadSelect').value;
  const semana_inicio = document.getElementById('semanaInicio').value;
  const json = await fetchJson(`/admin/api/matriz-cupos?unidad=${encodeURIComponent(unidad)}&semana_inicio=${encodeURIComponent(semana_inicio)}`);
  matriz = json.data;
  renderTables();
}

// FIX: [double-submit] Added loading-state locks to prevent duplicate requests
// when a user clicks Cargar, Guardar or Publicar multiple times in quick succession.
document.getElementById('btnCargar').addEventListener('click', async () => {
  const btn = document.getElementById('btnCargar');
  if (btn.disabled) return;
  btn.disabled = true;
  try { await cargarMatriz(); } catch (e) { alert(e.message); } finally { btn.disabled = false; }
});

document.getElementById('btnGuardarBorrador').addEventListener('click', async () => {
  const btn = document.getElementById('btnGuardarBorrador');
  if (btn.disabled) return;
  btn.disabled = true;
  try {
    const unidad = document.getElementById('unidadSelect').value;
    const semana_inicio = document.getElementById('semanaInicio').value;
    const payload = collectPayload();
    await fetchJson('/admin/api/matriz-cupos/borrador', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ unidad, semana_inicio, ...payload })
    });
    await cargarMatriz();
    alert('Borrador guardado');
  } catch (e) { alert(e.message); } finally { btn.disabled = false; }
});

document.getElementById('btnPublicar').addEventListener('click', async () => {
  // FIX: [double-submit] Disable publish button during async operation
  const btn = document.getElementById('btnPublicar');
  if (btn.disabled) return;
  btn.disabled = true;
  try {
    const validacion = validarConsistenciaAntesPublicar();
    if (!validacion.ok) {
      mostrarInconsistenciasPublicacion(validacion.details);
      btn.disabled = false;
      return;
    }

    const unidad = document.getElementById('unidadSelect').value;
    const semana_inicio = document.getElementById('semanaInicio').value;
    const payload = collectPayload();
    await fetchJson('/admin/api/matriz-cupos/borrador', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ unidad, semana_inicio, ...payload })
    });
    await fetchJson('/admin/api/matriz-cupos/publicar', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ unidad, semana_inicio })
    });
    await cargarMatriz();
    await cargarMatricesPublicadas();
    alert('Matriz publicada');
  } catch (e) {
    const msg = String(e.message || '');
    if (msg.toLowerCase().includes('franja') && msg.toLowerCase().includes('super')) {
      const details = msg.includes(':') ? msg.split(':').slice(1).join(':').split(';').map(x => x.trim()).filter(Boolean) : [];
      mostrarInconsistenciasPublicacion(details);
    } else {
      alert(e.message);
    }
  } finally {
    btn.disabled = false;
  }
});

// ── Matrices Publicadas ────────────────────────────────────────────

const MESES_ES = ['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
function labelSemana(inicio, fin) {
  if (!inicio || !fin) return '—';
  const [, , dIni] = inicio.split('-');
  const [, mFin, dFin] = fin.split('-');
  return `Matriz del ${parseInt(dIni)} - ${parseInt(dFin)} de ${MESES_ES[parseInt(mFin)-1]}`;
}

let _sortMpCol = null, _sortMpDir = 1;

function renderMatricesPublicadas(data) {
  const tbody = document.getElementById('tbodyMatricesPublicadas');
  if (!data.length) { tbody.innerHTML = '<tr><td colspan="4" class="text-muted text-center p-3">Sin matrices publicadas.</td></tr>'; return; }
  tbody.innerHTML = data.map(m => `
    <tr data-id="${m.id}">
      <td>${escapeHtml(labelSemana(m.semana_inicio, m.semana_fin))}</td>
      <td>${escapeHtml(m.unidad) || '—'}</td>
      <td>${escapeHtml(m.publicado_at) || '—'}</td>
      <td class="d-flex gap-1">
        <button class="btn btn-sm btn-outline-primary" onclick="visualizarMatriz('${escapeHtml((m.unidad || '').replace(/'/g, '\\\''))}', '${escapeHtml(m.semana_inicio || '')}')" title="Ver matriz">
          <i class="bi bi-eye"></i>
        </button>
        <button class="btn btn-sm btn-outline-danger" onclick="eliminarMatriz(${m.id})" title="Eliminar matriz">
          <i class="bi bi-trash"></i>
        </button>
      </td>
    </tr>`).join('');
}

async function visualizarMatriz(unidad, semanaInicio) {
  try {
    if (unidad) document.getElementById('unidadSelect').value = unidad;
    if (semanaInicio) document.getElementById('semanaInicio').value = semanaInicio;
    await cargarMatriz();
    document.getElementById('estadoMatriz').scrollIntoView({ behavior: 'smooth', block: 'center' });
  } catch (e) {
    alert(`No fue posible visualizar la matriz: ${e.message}`);
  }
}

async function cargarMatricesPublicadas() {
  try {
    const resp = await fetchJson('/admin/api/matrices-publicadas');
    const data = Array.isArray(resp.data) ? resp.data : [];
    renderMatricesPublicadas(data);
  } catch(e) {
    document.getElementById('tbodyMatricesPublicadas').innerHTML =
      `<tr><td colspan="4" class="text-danger p-3">${e.message}</td></tr>`;
  }
}

async function eliminarMatriz(id) {
  if (!confirm('¿Eliminar esta matriz publicada? Esta acción no se puede deshacer.')) return;
  try {
    await fetchJson(`/admin/api/matrices-publicadas/${id}`, { method: 'DELETE' });
    await cargarMatricesPublicadas();
  } catch(e) { alert(e.message); }
}

// Filtro de búsqueda
document.getElementById('filtroMatrices').addEventListener('input', function() {
  const q = this.value.toLowerCase();
  document.querySelectorAll('#tbodyMatricesPublicadas tr').forEach(tr => {
    tr.style.display = tr.innerText.toLowerCase().includes(q) ? '' : 'none';
  });
});

// Ordenamiento en tabla matrices publicadas
document.querySelectorAll('.sortable-mp').forEach(th => {
  th.addEventListener('click', function() {
    const col = parseInt(this.dataset.col);
    if (_sortMpCol === col) _sortMpDir = -_sortMpDir; else { _sortMpCol = col; _sortMpDir = 1; }
    const tbody = document.getElementById('tbodyMatricesPublicadas');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    rows.sort((a, b) => {
      const ax = a.cells[col]?.innerText || '';
      const bx = b.cells[col]?.innerText || '';
      return ax.localeCompare(bx, 'es') * _sortMpDir;
    });
    rows.forEach(r => tbody.appendChild(r));
    document.querySelectorAll('.sort-icon-mp').forEach(ic => ic.textContent = '⇅');
    this.querySelector('.sort-icon-mp').textContent = _sortMpDir === 1 ? '↑' : '↓';
  });
});

document.addEventListener('DOMContentLoaded', async () => {
  document.getElementById('semanaInicio').value = mondayOfCurrentWeek();
  try { await cargarMatriz(); } catch (e) { alert(e.message); }
  await cargarMatricesPublicadas();
});

