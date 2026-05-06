// =============================================================================
// admin_configuracion_roles.js
// Módulo para gestión de Roles y Matriz de Permisos
// =============================================================================

// Usar funciones centralizadas desde admin_configuracion_base.js
const { byId, escapeHtml, getCsrfToken, showUiError, showUiSuccess, fetchJson } = window.AdminConfigCommon;

let roles = [];
let permisos = [];
let currentMatrixVisiblePermIds = [];
let modalTextoEl = null;
let modalTexto = null;

const adminConfigEl = document.getElementById('adminConfigData');
const CURRENT_SESSION_ROLE_IDS = (() => {
  const raw = adminConfigEl && adminConfigEl.dataset ? adminConfigEl.dataset.currentSessionRoleIds : '[]';
  try {
    const parsed = JSON.parse(raw || '[]');
    return Array.isArray(parsed) ? parsed.map((v) => Number(v)).filter((v) => Number.isFinite(v)) : [];
  } catch (_err) {
    return [];
  }
})();

// ===== HELPER FUNCTIONS =====

function notifyAndReload(title, message, delayMs = 1400) {
  showUiSuccess(message, title);
  setTimeout(() => window.location.reload(), delayMs);
}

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

  byId('textoCodigo').parentElement.classList.toggle('d-none', tipo !== 'rol');
  byId('franjaFields').classList.toggle('d-none', true); // Roles don't use franjaFields
  modalTexto.show();
}

// ===== MATRIX FUNCTIONS =====

function _permActionClass(action) {
  const map = { 'view': 'bg-light', 'create': 'bg-info bg-opacity-10', 'edit': 'bg-warning bg-opacity-10', 'delete': 'bg-danger bg-opacity-10' };
  return map[action] || 'bg-light';
}

function _updateRoleCounter(rolId) {
  const row = byId('matrizBody')?.querySelector(`tr[data-rol-id="${rolId}"]`);
  if (!row) return;

  const checkedCount = Array.from(row.querySelectorAll('.mx-perm:checked')).length;
  const initialVisible = parseInt(row.dataset.initialVisibleChecked || '0', 10);
  const baseCount = parseInt(row.dataset.basePermCount || '0', 10);

  // Mostrar qué estará guardado si presiono el botón
  const preserved = baseCount - initialVisible;
  const newTotal = preserved + checkedCount;

  const counter = row.querySelector('.rbac-role-count');
  if (counter) {
    counter.textContent = `${newTotal} permisos actuales`;
  }
}

function cargarMatrizPermisos() {
  const filtro = (byId('filtroRoles')?.value || '').toLowerCase();
  const filtroAccion = (byId('filtroAccionPermiso')?.value || 'all').toLowerCase();
  const thead = byId('matrizHead');
  const tbody = byId('matrizBody');

  if (!permisos.length) {
    thead.innerHTML = '<tr><th colspan="3" class="text-muted p-3">No hay modulos/permisos disponibles</th></tr>';
    tbody.innerHTML = '';
    return;
  }

  const allCols = [];
  for (const mod of permisos) {
    for (const p of (mod.permisos || [])) {
      allCols.push({ modNombre: mod.nombre, permId: p.id, permAccion: p.accion, modCodigo: mod.codigo });
    }
  }

  const cols = allCols.filter(c => filtroAccion === 'all' || String(c.permAccion).toLowerCase() === filtroAccion);
  currentMatrixVisiblePermIds = cols.map(c => c.permId);

  if (!cols.length) {
    thead.innerHTML = '<tr><th class="text-muted p-3">No hay permisos para el filtro seleccionado.</th></tr>';
    tbody.innerHTML = '';
    return;
  }

  const groupedByModule = {};
  for (const c of cols) {
    if (!groupedByModule[c.modNombre]) groupedByModule[c.modNombre] = [];
    groupedByModule[c.modNombre].push(c);
  }

  const moduleGroups = Object.keys(groupedByModule)
    .map(modName => `<th colspan="${groupedByModule[modName].length}" class="text-center rbac-module-head" title="${modName}">${modName}</th>`)
    .join('');

  const permHeaders = cols.map(c =>
    `<th class="text-center px-1 rbac-perm-head ${_permActionClass(c.permAccion)}" title="${c.modNombre} - ${c.permAccion}"><div class="rbac-perm-label">${c.permAccion}</div></th>`
  ).join('');

  thead.innerHTML = `
    <tr>
      <th rowspan="2" class="align-middle rbac-module-head" style="position:sticky;left:0;z-index:7;border-right:2px solid #dee2e6">Rol</th>
      ${moduleGroups}
      <th rowspan="2" class="align-middle text-center rbac-module-head" style="position:sticky;right:0;z-index:7;border-left:2px solid #dee2e6"><i class="bi bi-floppy2"></i></th>
    </tr>
    <tr>${permHeaders}</tr>
  `;

  const filteredRoles = roles.filter(r =>
    !filtro || r.nombre.toLowerCase().includes(filtro) || r.codigo.toLowerCase().includes(filtro)
  );

  tbody.innerHTML = filteredRoles.map(rol => {
    const permSet = new Set((rol.permisos || []).map(p => p.id));
    const initialVisibleChecked = cols.filter(c => permSet.has(c.permId)).length;
    const cells = cols.map(c =>
      `<td class="text-center p-1 ${_permActionClass(c.permAccion)}"><input type="checkbox" class="form-check-input mx-perm" data-rol="${rol.id}" data-perm="${c.permId}" ${permSet.has(c.permId) ? 'checked' : ''}></td>`
    ).join('');
    return `
      <tr data-rol-id="${rol.id}" data-base-perm-count="${permSet.size}" data-initial-visible-checked="${initialVisibleChecked}">
        <td class="rbac-role-cell">
          <div class="d-flex align-items-center gap-1 flex-nowrap">
            <button class="btn btn-link btn-sm p-0 text-secondary flex-shrink-0" onclick="editRol(${rol.id})" title="Editar rol"><i class="bi bi-pencil-square"></i></button>
            <button class="btn btn-link btn-sm p-0 text-danger flex-shrink-0" onclick="delRol(${rol.id})" title="Eliminar rol"><i class="bi bi-trash3"></i></button>
            <div class="ms-1 overflow-hidden">
              <div class="fw-semibold small lh-sm text-truncate" title="${escapeHtml(rol.nombre)}">${escapeHtml(rol.nombre)}</div>
              <div class="rbac-role-code text-truncate">${escapeHtml(rol.codigo)}</div>
              <div class="rbac-role-count">${permSet.size} permisos activos</div>
            </div>
          </div>
        </td>
        ${cells}
        <td class="text-center rbac-save-cell">
          <button class="btn btn-sm btn-guardar-rol py-1 px-2" data-rol="${rol.id}" disabled onclick="guardarPermisosRol(${rol.id})" title="Guardar cambios de este rol">
            <i class="bi bi-check2-circle"></i>
          </button>
        </td>
      </tr>`;
  }).join('') || `<tr><td colspan="${cols.length + 2}" class="text-muted p-3 text-center">Sin roles definidos.</td></tr>`;

  document.querySelectorAll('#matrizBody .mx-perm').forEach(cb => {
    cb.addEventListener('change', () => {
      const rolId = cb.dataset.rol;
      const btn = document.querySelector(`#matrizBody .btn-guardar-rol[data-rol="${rolId}"]`);
      if (btn) { btn.disabled = false; btn.classList.add('btn-warning'); }
      _updateRoleCounter(rolId);
    });
  });
}

function renderMatrizPermisos() {
  // FIX: [Bug 2] Keep legacy renderer alias while the canonical function is cargarMatrizPermisos.
  cargarMatrizPermisos();
}

window.guardarPermisosRol = async function(rolId) {
  const rol = roles.find(r => r.id === rolId);
  if (!rol) return;
  const visibleChecked = Array.from(document.querySelectorAll(`#matrizBody .mx-perm[data-rol="${rolId}"]:checked`))
    .map(x => parseInt(x.dataset.perm, 10));
  const existingAll = new Set((rol.permisos || []).map(p => p.id));
  const visibleSet = new Set(currentMatrixVisiblePermIds);

  const preserved = Array.from(existingAll).filter(id => !visibleSet.has(id));
  const permiso_ids = Array.from(new Set([...preserved, ...visibleChecked]));
  try {
    await fetchJson(`/admin/api/roles/${rolId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ codigo: rol.codigo, nombre: rol.nombre, activo: rol.activo, permiso_ids })
    });
    rol.permisos = permiso_ids.map(id => ({ id }));
    const row = document.querySelector(`#matrizBody tr[data-rol-id="${rolId}"]`);
    if (row) {
      row.dataset.basePermCount = String(permiso_ids.length);
      row.dataset.initialVisibleChecked = String(visibleChecked.length);
    }
    _updateRoleCounter(rolId);
    const btn = document.querySelector(`#matrizBody .btn-guardar-rol[data-rol="${rolId}"]`);
    if (btn) {
      btn.disabled = true;
      btn.classList.remove('btn-warning');
      btn.classList.add('btn-outline-success');
      setTimeout(() => { btn.classList.remove('btn-outline-success'); }, 1500);
    }

    if (CURRENT_SESSION_ROLE_IDS.includes(rolId)) {
      notifyAndReload('Permisos actualizados', 'Tus permisos cambiaron. Se recargara la pagina para aplicar los accesos actualizados.');
    } else {
      showUiSuccess('Permisos del rol guardados.');
    }
  } catch (e) {
    if (e.status === 403) {
      notifyAndReload('Permisos insuficientes', 'No tienes permiso para editar roles. Si te lo revocaste, vuelve a iniciar sesion con una cuenta autorizada.');
      return;
    }
    showUiError('Error guardando permisos', e.message || 'No fue posible guardar los permisos del rol.');
  }
};

// ===== GLOBAL EVENT HANDLERS =====

window.editRol = function(id) {
  const r = roles.find(x => x.id === id);
  if (r) openModal('rol', 'Editar rol', r);
};

window.delRol = async function(id) {
  if (!confirm('Eliminar rol?')) return;
  try {
    await fetchJson(`/admin/api/roles/${id}`, { method: 'DELETE' });
    await cargarDatos();
    showUiSuccess('Rol eliminado.');
  } catch (e) {
    showUiError('Error eliminando rol', e.message);
  }
};

// ===== DATA LOADING =====

async function cargarDatos() {
  try {
    const [rolesData, permisosData] = await Promise.all([
      fetchJson('/admin/api/roles'),
      fetchJson('/admin/api/permisos')
    ]);

    roles = rolesData.data || [];
    permisos = permisosData.data || [];

    cargarMatrizPermisos();
  } catch (e) {
    showUiError('Error cargando datos', e.message);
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
      const codigo = byId('textoCodigo').value.trim();

      if (tipo !== 'rol') {
        showUiError('Validacion', 'Este formulario solo maneja roles.');
        return;
      }

      if (!codigo) {
        showUiError('Validacion', 'El codigo del rol es obligatorio.');
        return;
      }

      if (!nombre) {
        showUiError('Validacion', 'El nombre del rol es obligatorio.');
        return;
      }

      let url = '', method = 'POST';
      if (id) {
        url = `/admin/api/roles/${id}`;
        method = 'PUT';
      } else {
        url = '/admin/api/roles';
      }

      try {
        await fetchJson(url, {
          method: method,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ codigo, nombre, activo: true, permiso_ids: [] })
        });
        modalTexto?.hide();
        await cargarDatos();
        const accion = id ? 'actualizado' : 'creado';
        showUiSuccess(`Rol ${accion}.`);
      } catch (error) {
        showUiError(
          'Error guardando rol',
          error.message || 'No fue posible guardar el rol.',
          [error.errorCode ? `Codigo: ${error.errorCode}` : '', error.requestId ? `Request ID: ${error.requestId}` : ''].filter(Boolean).join(' · ')
        );
      }
    });
  }

  // Attach filter handlers
  if (byId('filtroRoles')) {
    byId('filtroRoles').addEventListener('input', cargarMatrizPermisos);
  }
  if (byId('filtroAccionPermiso')) {
    byId('filtroAccionPermiso').addEventListener('change', cargarMatrizPermisos);
  }

  // Button handler
  if (byId('btnNuevoRol')) {
    byId('btnNuevoRol').addEventListener('click', () => openModal('rol', 'Nuevo rol'));
  }

  // Load initial data
  cargarDatos();
});
