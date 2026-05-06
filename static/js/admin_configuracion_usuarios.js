// =============================================================================
// admin_configuracion_usuarios.js
// Módulo para gestión de Usuarios, Administradores y Restricciones
// =============================================================================

// Usar funciones centralizadas desde admin_configuracion_base.js
const { byId, escapeHtml, getCsrfToken, showUiError, showUiSuccess, fetchJson } = window.AdminConfigCommon;

let administradores = [];
let usuariosCredenciales = [];
let usuariosRestricciones = [];
let roles = [];
let unidadesFuncionales = [];
let modalCredencialesEl = null;
let modalCredenciales = null;
let modalRestriccionesEl = null;
let modalRestricciones = null;

// ===== MODAL MANAGEMENT =====

function initializeModals() {
  modalCredencialesEl = byId('modalCredenciales');
  if (modalCredencialesEl && window.bootstrap && window.bootstrap.Modal) {
    modalCredenciales = new bootstrap.Modal(modalCredencialesEl);
  }

  modalRestriccionesEl = byId('modalRestricciones');
  if (modalRestriccionesEl && window.bootstrap && window.bootstrap.Modal) {
    modalRestricciones = new bootstrap.Modal(modalRestriccionesEl);
  }
}

function openCredencialesModal(tipo, data = null) {
  if (!modalCredenciales) {
    console.warn('Modal de credenciales no disponible en esta vista.');
    return;
  }

  const id = data?.id || '';
  const isEdit = !!id;
  byId('credencialesId').value = id;
  byId('credencialesTipo').value = tipo;
  byId('credencialesUsuario').value = data?.usuario || '';
  byId('credencialesNombre').value = data?.nombre || '';
  byId('credencialesApellido').value = data?.apellido || '';
  byId('credencialesEmail').value = data?.email || '';
  byId('credencialesPassword').value = '';
  byId('credencialesActivo').checked = data?.activo !== false;

  const adminFieldsDiv = byId('adminFields');
  const usuarioFieldsDiv = byId('usuarioFields');
  const modalTitle = byId('modalCredencialesTitle');

  if (tipo === 'admin') {
    adminFieldsDiv.classList.remove('d-none');
    usuarioFieldsDiv.classList.add('d-none');
    modalTitle.textContent = isEdit ? 'Editar administrador' : 'Nuevo administrador';
  } else {
    adminFieldsDiv.classList.add('d-none');
    usuarioFieldsDiv.classList.remove('d-none');
    modalTitle.textContent = isEdit ? 'Editar usuario operativo' : 'Nuevo usuario operativo';
  }

  renderCredencialesRoleChecks(data?.roles?.map(r => r.id) || []);
  byId('credencialesPasswordHelp').textContent = isEdit
    ? 'Deja en blanco para no cambiar.'
    : 'Mínimo 8 caracteres.';

  modalCredenciales.show();
}

async function openRestriccionesModal(usuarioId) {
  const user = usuariosCredenciales.find(u => u.id === usuarioId);
  if (!user) return;

  byId('restricUsuarioId').value = String(usuarioId);
  byId('restricUsuarioNombre').value = `${user.nombre || ''} ${user.apellido || ''} (${user.email})`;

  const userRestr = usuariosRestricciones.find(r => r.usuario_id === usuarioId);
  const selectedUnitIds = userRestr?.unidades?.map(u => u.id) || [];

  renderRestriccionesUnidadChecks(selectedUnitIds);
  modalRestricciones.show();
}

function renderCredencialesRoleChecks(selectedIds = []) {
  const container = byId('credencialesRolesChecks');
  if (!container) return;

  container.innerHTML = roles.map(role => `
    <div class="form-check">
      <input class="form-check-input credenciales-role-check" type="checkbox" id="credRol${role.id}" value="${role.id}" ${selectedIds.includes(role.id) ? 'checked' : ''}>
      <label class="form-check-label" for="credRol${role.id}">
        ${escapeHtml(role.nombre)} <span class="text-muted small">(${escapeHtml(role.codigo)})</span>
      </label>
    </div>
  `).join('');
}

function renderRestriccionesUnidadChecks(selectedIds = []) {
  const container = byId('restricUnidadesChecks');
  if (!container) return;

  container.innerHTML = unidadesFuncionales.map(unidad => `
    <div class="form-check">
      <input class="form-check-input restric-unidad-check" type="checkbox" id="restricUnit${unidad.id}" value="${unidad.id}" ${selectedIds.includes(unidad.id) ? 'checked' : ''}>
      <label class="form-check-label" for="restricUnit${unidad.id}">
        ${escapeHtml(unidad.nombre)}
      </label>
    </div>
  `).join('');
}

// ===== RENDER FUNCTIONS =====

function renderAdmins() {
  const tbody = byId('tbodyAdmins');
  if (!tbody) return;
  tbody.innerHTML = administradores.map(a => `
    <tr>
      <td>${escapeHtml(a.usuario)}</td>
      <td>${escapeHtml(a.email) || '-'}</td>
      <td>${(a.roles || []).map(r => `<span class="badge bg-secondary me-1">${escapeHtml(r.codigo)}</span>`).join('')}</td>
      <td>${a.activo ? '<span class="badge bg-success">Activo</span>' : '<span class="badge bg-danger">Inactivo</span>'}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editCredenciales('admin', ${a.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delAdmin(${a.id})" ${a.usuario === 'admin_master' ? 'disabled title="No se puede eliminar admin_master"' : ''}><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="5" class="text-muted">Sin administradores</td></tr>';
}

function renderUsuariosCredenciales() {
  const tbody = byId('tbodyUsuariosCred');
  if (!tbody) return;
  tbody.innerHTML = usuariosCredenciales.map(u => `
    <tr>
      <td>${escapeHtml(u.nombre)} ${escapeHtml(u.apellido)}</td>
      <td>${escapeHtml(u.email)}</td>
      <td>${(u.roles || []).map(r => `<span class="badge bg-secondary me-1">${escapeHtml(r.codigo)}</span>`).join('')}</td>
      <td>${u.activo ? '<span class="badge bg-success">Activo</span>' : '<span class="badge bg-danger">Inactivo</span>'}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editCredenciales('usuario', ${u.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delUsuarioCred(${u.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="5" class="text-muted">Sin usuarios operativos</td></tr>';
}

function renderUsuariosRestricciones() {
  const tbody = byId('tbodyUsuariosRestricciones');
  if (!tbody) return;
  tbody.innerHTML = usuariosRestricciones.map(ur => `
    <tr>
      <td>${escapeHtml(ur.nombre)} ${escapeHtml(ur.apellido)}</td>
      <td>${escapeHtml(ur.email)}</td>
      <td>${(ur.unidades || []).map(u => `<span class="badge bg-info me-1">${escapeHtml(u.nombre)}</span>`).join('')}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editUsuarioRestricciones(${ur.usuario_id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delUsuarioRestricciones(${ur.usuario_id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="4" class="text-muted">Sin restricciones asignadas</td></tr>';
}

function attachTextFilter(inputId, tbodyId) {
  const input = byId(inputId);
  if (!input) return;

  input.addEventListener('input', () => {
    const q = input.value.toLowerCase();
    const tbody = byId(tbodyId);
    if (!tbody) return;

    Array.from(tbody.querySelectorAll('tr')).forEach(row => {
      row.style.display = q && !row.textContent.toLowerCase().includes(q) ? 'none' : '';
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

// ===== GLOBAL EVENT HANDLERS =====

window.editCredenciales = function(tipo, id) {
  if (tipo === 'admin') {
    const a = administradores.find(x => x.id === id);
    if (a) openCredencialesModal('admin', a);
  } else {
    const u = usuariosCredenciales.find(x => x.id === id);
    if (u) openCredencialesModal('usuario', u);
  }
};

window.delAdmin = async function(id) {
  const a = administradores.find(x => x.id === id);
  if (!a) return;
  if (a.usuario === 'admin_master') {
    showUiError('Operacion no permitida', 'No se puede eliminar admin_master.');
    return;
  }
  if (!confirm(`Eliminar administrador ${a.usuario}? Esta accion no se puede deshacer.`)) return;
  try {
    await fetchJson(`/admin/api/administradores/${id}`, { method: 'DELETE' });
    await cargarDatos();
    showUiSuccess('Administrador eliminado.');
  } catch (e) {
    showUiError('Error eliminando administrador', e.message);
  }
};

window.delUsuarioCred = async function(id) {
  const u = usuariosCredenciales.find(x => x.id === id);
  if (!u) return;
  if (!confirm(`Eliminar credenciales de ${u.email}? Esta accion no se puede deshacer.`)) return;
  try {
    await fetchJson(`/admin/api/usuarios-credenciales/${id}`, { method: 'DELETE' });
    await cargarDatos();
    showUiSuccess('Usuario eliminado.');
  } catch (e) {
    showUiError('Error eliminando usuario', e.message);
  }
};

window.editUsuarioRestricciones = async function(usuarioId) {
  try {
    await openRestriccionesModal(usuarioId);
  } catch (e) {
    showUiError('Error cargando restricciones', 'No se pudieron cargar las restricciones del usuario.', e.message);
  }
};

window.delUsuarioRestricciones = async function(usuarioId) {
  const u = (usuariosRestricciones || []).find((x) => Number(x.usuario_id) === Number(usuarioId));
  const nombre = u?.nombre || `Usuario ${usuarioId}`;
  if (!confirm(`Quitar todas las unidades asignadas a ${nombre}?`)) return;
  try {
    await fetchJson(`/admin/api/usuarios-restricciones/${usuarioId}`, { method: 'DELETE' });
    await cargarDatos();
    showUiSuccess('Restricciones eliminadas.');
  } catch (e) {
    showUiError('Error eliminando restricciones', e.message);
  }
};

// ===== DATA LOADING =====

async function cargarDatos() {
  try {
    const [rolesData, unidadesData, adminsData, usuariosData, restriccionesData] = await Promise.all([
      fetchJson('/admin/api/roles'),
      fetchJson('/admin/api/unidades'),
      fetchJson('/admin/api/administradores', { _silentDenied: true }).catch(() => ({ data: [] })),
      fetchJson('/admin/api/usuarios-credenciales', { _silentDenied: true }).catch(() => ({ data: [] })),
      fetchJson('/admin/api/usuarios-restricciones', { _silentDenied: true }).catch(() => ({ data: [] }))
    ]);

    roles = rolesData.data || [];
    unidadesFuncionales = (unidadesData.data || []).map((x) => ({
      id: Number(x.id),
      nombre: x.nombre
    })).filter((x) => Number.isFinite(x.id));
    administradores = adminsData.data || [];
    usuariosCredenciales = usuariosData.data || [];
    usuariosRestricciones = restriccionesData.data || [];

    renderAdmins();
    renderUsuariosCredenciales();
    renderUsuariosRestricciones();
  } catch (e) {
    showUiError('Error cargando datos', e.message);
  }
}

// ===== FORM SUBMISSION =====

document.addEventListener('DOMContentLoaded', () => {
  initializeModals();

  // Botones para abrir modales
  if (byId('btnNuevoAdmin')) {
    byId('btnNuevoAdmin').addEventListener('click', () => openCredencialesModal('admin'));
  }
  if (byId('btnNuevoUsuarioCred')) {
    byId('btnNuevoUsuarioCred').addEventListener('click', () => openCredencialesModal('usuario'));
  }

  // Form de credenciales
  if (byId('formCredenciales')) {
    byId('formCredenciales').addEventListener('submit', async (e) => {
      e.preventDefault();

      try {
        const id = byId('credencialesId').value;
        const tipo = byId('credencialesTipo').value;
        const email = byId('credencialesEmail').value.trim();
        const password = byId('credencialesPassword').value.trim();
        const activo = byId('credencialesActivo').checked;
        const role_ids = Array.from(document.querySelectorAll('.credenciales-role-check:checked')).map(x => parseInt(x.value, 10));

        if (!email || !email.includes('@')) {
          showUiError('Validacion', 'Email valido es obligatorio.');
          return;
        }

        if (!role_ids || role_ids.length === 0) {
          showUiError('Validacion', 'Debes seleccionar al menos un rol.');
          return;
        }

        let url, payload;
        const isEdit = !!id;
        const method = isEdit ? 'PUT' : 'POST';

        if (tipo === 'admin') {
          const usuario = byId('credencialesUsuario').value.trim();
          if (!usuario) {
            showUiError('Validacion', 'Usuario es obligatorio.');
            return;
          }
          url = isEdit ? `/admin/api/administradores/${id}` : '/admin/api/administradores';
          payload = { usuario, email, role_ids };
          if (isEdit) payload.activo = activo;
        } else {
          const nombre = byId('credencialesNombre').value.trim();
          const apellido = byId('credencialesApellido').value.trim();

          if (!nombre) {
            showUiError('Validacion', 'Nombre es obligatorio.');
            return;
          }

          if (!apellido) {
            showUiError('Validacion', 'Apellido es obligatorio.');
            return;
          }

          if (!isEdit && !password) {
            showUiError('Validacion', 'La contrasena es obligatoria para nuevos usuarios.');
            return;
          }

          if (password && password.length < 8) {
            showUiError('Validacion', 'La contrasena debe tener al menos 8 caracteres.');
            return;
          }

          url = isEdit ? `/admin/api/usuarios-credenciales/${id}` : '/admin/api/usuarios-credenciales';
          payload = { email, nombre, apellido, role_ids };
          if (isEdit) payload.activo = activo;
          if (password) payload.password = password;
        }

        await fetchJson(url, {
          method: method,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });

        modalCredenciales?.hide();
        await cargarDatos();

        const accion = isEdit ? 'actualizado' : 'creado';
        const tipoNombre = tipo === 'admin' ? 'Administrador' : 'Usuario operativo';
        showUiSuccess(`${tipoNombre} ${accion} exitosamente.`);

      } catch (error) {
        if (error.status === 403) {
          showUiError('Permisos insuficientes', 'No tienes permisos para esta accion. Recarga la pagina para sincronizar tus accesos.');
          return;
        }
        showUiError(
          'Error guardando credenciales',
          error.message || 'No fue posible completar la operacion.',
          [error.errorCode ? `Codigo: ${error.errorCode}` : '', error.requestId ? `Request ID: ${error.requestId}` : ''].filter(Boolean).join(' · ')
        );
      }
    });
  }

  // Form de restricciones
  if (byId('formRestriccionesUsuario')) {
    byId('formRestriccionesUsuario').addEventListener('submit', async (e) => {
      e.preventDefault();

      const usuarioId = parseInt(byId('restricUsuarioId').value, 10);
      const unidad_ids = Array.from(document.querySelectorAll('.restric-unidad-check:checked'))
        .map((x) => parseInt(x.value, 10))
        .filter((x) => Number.isFinite(x));

      if (!Number.isFinite(usuarioId)) {
        showUiError('Usuario invalido', 'No se pudo identificar el usuario seleccionado.');
        return;
      }

      if (!unidad_ids.length) {
        showUiError('Validacion', 'Debes seleccionar al menos una unidad funcional.');
        return;
      }

      try {
        await fetchJson(`/admin/api/usuarios-restricciones/${usuarioId}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ unidad_ids })
        });

        modalRestricciones?.hide();
        await cargarDatos();
        showUiSuccess('Restricciones guardadas exitosamente.');
      } catch (error) {
        showUiError('Error guardando restricciones', error.message || 'No fue posible guardar las restricciones.');
      }
    });
  }

  // Filtros y ordenamiento
  attachTextFilter('filtroAdmins', 'tbodyAdmins');
  attachTextFilter('filtroUsuariosCred', 'tbodyUsuariosCred');
  attachTextFilter('filtroUsuariosRestricciones', 'tbodyUsuariosRestricciones');

  attachSortHeaders('tablaAdmins');
  attachSortHeaders('tablaUsuariosCred');
  attachSortHeaders('tablaUsuariosRestricciones');

  // Cargar datos iniciales
  cargarDatos();
});
