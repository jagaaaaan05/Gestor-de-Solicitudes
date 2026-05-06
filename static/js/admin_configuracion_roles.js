// =============================================================================
// admin_configuracion_roles.js
// Matriz RBAC interactiva (roles x permisos)
// =============================================================================

const { byId, escapeHtml, showUiError, showUiSuccess, fetchJson, cache } = window.AdminConfigCommon;

const ADMIN_MASTER_CODE = 'ADMIN_MASTER';
const ADMIN_MASTER_REQUIRED_PERMS = ['admin.panel.view', 'config.view', 'config.edit'];

let roles = [];
let permissions = [];
let matrixByRole = {};
let originalMatrixByRole = {};
let dirtyRoles = new Set();
let autoSaveTimers = {};
let modalTexto = null;

function cloneMatrix(matrix) {
  const cloned = {};
  for (const key of Object.keys(matrix || {})) {
    cloned[String(key)] = [...(matrix[key] || [])].map((v) => Number(v));
  }
  return cloned;
}

function setStatusMessage(message, tone = 'muted') {
  const el = byId('matrizEstadoCambios');
  if (!el) return;
  el.className = 'small mt-2';
  if (tone === 'danger') el.classList.add('text-danger');
  else if (tone === 'success') el.classList.add('text-success');
  else if (tone === 'warning') el.classList.add('text-warning');
  else el.classList.add('text-muted');
  el.textContent = message;
}

function updateActionButtons() {
  const hasChanges = dirtyRoles.size > 0;
  const btnSave = byId('btnGuardarMatriz');
  const btnCancel = byId('btnCancelarMatriz');
  if (btnSave) btnSave.disabled = !hasChanges;
  if (btnCancel) btnCancel.disabled = !hasChanges;
  if (!hasChanges) setStatusMessage('Sin cambios pendientes.');
}

function initializeModal() {
  const modalEl = byId('modalTexto');
  if (modalEl && window.bootstrap && window.bootstrap.Modal) {
    modalTexto = new bootstrap.Modal(modalEl);
  }
}

function openModal(tipo, title, data = {}) {
  if (!modalTexto) return;
  byId('modalTextoTitle').textContent = title;
  byId('textoTipo').value = tipo;
  byId('textoId').value = data.id || '';
  byId('textoCodigo').value = data.codigo || '';
  byId('textoNombre').value = data.nombre || '';
  byId('textoCodigo').parentElement.classList.toggle('d-none', tipo !== 'rol');
  byId('franjaFields').classList.add('d-none');
  modalTexto.show();
}

function getRoleById(roleId) {
  return roles.find((r) => Number(r.id) === Number(roleId));
}

function getRolePermissionIdsFromUi(roleId) {
  return Array.from(
    document.querySelectorAll(`.permission-checkbox[data-role-id="${roleId}"]:checked`)
  ).map((cb) => Number(cb.dataset.permissionId));
}

function getPermissionCodes(ids) {
  const byIdMap = new Map(permissions.map((p) => [Number(p.id), String(p.codigo)]));
  return ids.map((id) => byIdMap.get(Number(id))).filter(Boolean);
}

function validateRolePermissions(roleId, permissionIds) {
  const role = getRoleById(roleId);
  if (!role) return { valid: false, message: 'Rol no encontrado en memoria.' };

  if (!permissionIds.length) {
    return { valid: false, message: 'No se puede dejar un rol sin permisos.' };
  }

  if (String(role.codigo || '').toUpperCase() === ADMIN_MASTER_CODE) {
    const selectedCodes = new Set(getPermissionCodes(permissionIds));
    const missing = ADMIN_MASTER_REQUIRED_PERMS.filter((code) => !selectedCodes.has(code));
    if (missing.length) {
      return {
        valid: false,
        message: `ADMIN_MASTER debe conservar permisos criticos: ${missing.join(', ')}`,
      };
    }
  }

  return { valid: true };
}

function renderMatrizPermisos() {
  const filtroRol = (byId('filtroRoles')?.value || '').toLowerCase();
  const filtroAccion = (byId('filtroAccionPermiso')?.value || 'all').toLowerCase();

  const visiblePermissions = permissions.filter((perm) => {
    if (filtroAccion === 'all') return true;
    return String(perm.accion || '').toLowerCase() === filtroAccion;
  });

  const visibleRoles = roles.filter((role) => {
    const nombre = String(role.nombre || '').toLowerCase();
    const codigo = String(role.codigo || '').toLowerCase();
    return !filtroRol || nombre.includes(filtroRol) || codigo.includes(filtroRol);
  });

  const thead = byId('matrizHead');
  const tbody = byId('matrizPermisosTbody');
  if (!thead || !tbody) return;

  if (!visiblePermissions.length) {
    thead.innerHTML = '<tr><th class="p-3 text-muted">No hay permisos para este filtro.</th></tr>';
    tbody.innerHTML = '';
    return;
  }

  thead.innerHTML = `
    <tr>
      <th class="align-middle" style="position:sticky;left:0;z-index:5;background:#fff;min-width:240px">Rol</th>
      ${visiblePermissions
        .map(
          (perm) => `<th class="text-center small" title="${escapeHtml(perm.codigo)}">${escapeHtml(perm.codigo)}</th>`
        )
        .join('')}
    </tr>
  `;

  tbody.innerHTML = visibleRoles
    .map((role) => {
      const rolePermSet = new Set((matrixByRole[String(role.id)] || []).map((v) => Number(v)));
      const cells = visiblePermissions
        .map((perm) => {
          const checked = rolePermSet.has(Number(perm.id)) ? 'checked' : '';
          return `
            <td class="text-center">
              <input
                type="checkbox"
                class="form-check-input permission-checkbox"
                data-role-id="${role.id}"
                data-permission-id="${perm.id}"
                ${checked}
              >
            </td>
          `;
        })
        .join('');

      return `
        <tr data-role-id="${role.id}">
          <td style="position:sticky;left:0;z-index:4;background:#fff">
            <div class="d-flex align-items-center gap-2">
              <i class="bi bi-person-badge"></i>
              <div>
                <strong>${escapeHtml(role.nombre || '')}</strong>
                <div class="small text-muted">${escapeHtml(role.codigo || '')}</div>
              </div>
            </div>
          </td>
          ${cells}
        </tr>
      `;
    })
    .join('');

  document.querySelectorAll('.permission-checkbox').forEach((cb) => {
    cb.addEventListener('change', onPermissionCheckboxChange);
  });
}

async function cargarMatrizPermisos() {
  try {
    const response = await fetchJson('/admin/api/roles/matriz');
    const payload = response.data || {};
    roles = payload.roles || [];
    permissions = payload.permissions || [];
    matrixByRole = cloneMatrix(payload.matrix || {});
    originalMatrixByRole = cloneMatrix(payload.matrix || {});
    dirtyRoles = new Set();
    updateActionButtons();
    renderMatrizPermisos();
  } catch (err) {
    showUiError('Error cargando matriz', err.message || 'No fue posible cargar la matriz RBAC.');
  }
}

function markRoleDirty(roleId) {
  dirtyRoles.add(String(roleId));
  setStatusMessage(`Cambios pendientes en ${dirtyRoles.size} rol(es).`, 'warning');
  updateActionButtons();
}

async function guardarMatrizPermisos() {
  if (!dirtyRoles.size) return;
  const queue = [...dirtyRoles];
  for (const roleId of queue) {
    const ok = await guardarPermisosRolMatriz(roleId, false);
    if (!ok) return;
  }
  setStatusMessage('Cambios guardados correctamente.', 'success');
  showUiSuccess('Cambios guardados', 'Matriz RBAC actualizada.');
}

window.cargarMatrizPermisos = cargarMatrizPermisos;
window.guardarMatrizPermisos = guardarMatrizPermisos;

function cancelarMatrizPermisos() {
  matrixByRole = cloneMatrix(originalMatrixByRole);
  dirtyRoles = new Set();
  updateActionButtons();
  renderMatrizPermisos();
  setStatusMessage('Cambios descartados.', 'muted');
}

async function guardarPermisosRolMatriz(roleId, silent) {
  const parsedRoleId = Number(roleId);
  const permissionIds = getRolePermissionIdsFromUi(parsedRoleId);
  const validation = validateRolePermissions(parsedRoleId, permissionIds);
  if (!validation.valid) {
    showUiError('Validacion RBAC', validation.message);
    return false;
  }

  try {
    await fetchJson('/admin/api/roles/matriz/update', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ role_id: parsedRoleId, permission_ids: permissionIds }),
    });

    matrixByRole[String(parsedRoleId)] = [...permissionIds];
    originalMatrixByRole[String(parsedRoleId)] = [...permissionIds];
    dirtyRoles.delete(String(parsedRoleId));
    if (cache && typeof cache.clear === 'function') {
      cache.clear('roles_matriz');
    }

    updateActionButtons();
    if (!silent) {
      showUiSuccess('Permisos guardados', 'Cambios aplicados para el rol seleccionado.');
    }
    return true;
  } catch (err) {
    showUiError('Error guardando permisos', err.message || 'No fue posible guardar la matriz RBAC.');
    return false;
  }
}

function scheduleAutoSave(roleId) {
  const key = String(roleId);
  if (autoSaveTimers[key]) {
    clearTimeout(autoSaveTimers[key]);
  }
  autoSaveTimers[key] = setTimeout(async () => {
    delete autoSaveTimers[key];
    await guardarPermisosRolMatriz(key, true);
  }, 900);
}

function onPermissionCheckboxChange(event) {
  const checkbox = event.target;
  const roleId = checkbox.dataset.roleId;
  if (!roleId) return;

  const selectedIds = getRolePermissionIdsFromUi(roleId);
  const validation = validateRolePermissions(roleId, selectedIds);
  if (!validation.valid) {
    checkbox.checked = !checkbox.checked;
    showUiError('Validacion RBAC', validation.message);
    return;
  }

  matrixByRole[String(roleId)] = [...selectedIds];
  markRoleDirty(roleId);
  scheduleAutoSave(roleId);
}

window.editRol = function editRol(id) {
  const role = getRoleById(id);
  if (role) openModal('rol', 'Editar rol', role);
};

window.delRol = async function delRol(id) {
  if (!confirm('Eliminar rol?')) return;
  try {
    await fetchJson(`/admin/api/roles/${id}`, { method: 'DELETE' });
    showUiSuccess('Rol eliminado.');
    await cargarMatrizPermisos();
  } catch (err) {
    showUiError('Error eliminando rol', err.message || 'No fue posible eliminar el rol.');
  }
};

document.addEventListener('DOMContentLoaded', () => {
  initializeModal();

  byId('filtroRoles')?.addEventListener('input', renderMatrizPermisos);
  byId('filtroAccionPermiso')?.addEventListener('change', renderMatrizPermisos);
  byId('btnGuardarMatriz')?.addEventListener('click', guardarMatrizPermisos);
  byId('btnCancelarMatriz')?.addEventListener('click', cancelarMatrizPermisos);
  byId('btnNuevoRol')?.addEventListener('click', () => openModal('rol', 'Nuevo rol'));

  if (byId('formTextoSimple')) {
    byId('formTextoSimple').addEventListener('submit', async (event) => {
      event.preventDefault();
      const roleId = byId('textoId').value;
      const nombre = (byId('textoNombre').value || '').trim();
      const codigo = (byId('textoCodigo').value || '').trim();

      if (!codigo || !nombre) {
        showUiError('Validacion', 'Codigo y nombre son obligatorios.');
        return;
      }

      const endpoint = roleId ? `/admin/api/roles/${roleId}` : '/admin/api/roles';
      const method = roleId ? 'PUT' : 'POST';

      try {
        await fetchJson(endpoint, {
          method,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ codigo, nombre, activo: true, permiso_ids: [] }),
        });
        modalTexto?.hide();
        showUiSuccess(`Rol ${roleId ? 'actualizado' : 'creado'}.`);
        await cargarMatrizPermisos();
      } catch (err) {
        showUiError('Error guardando rol', err.message || 'No fue posible guardar el rol.');
      }
    });
  }

  cargarMatrizPermisos();
});
