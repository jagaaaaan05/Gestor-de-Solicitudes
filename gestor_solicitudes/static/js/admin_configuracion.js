let roles = [];
let permisos = [];
let lugares = [];
let franjas = [];
let administradores = [];
let usuariosCredenciales = [];
let unidadesFuncionales = [];
let usuariosRestricciones = [];
let solicitudVentana = null;
let solicitudPreviewHandlersBound = false;
let currentMatrixVisiblePermIds = [];
const diasSemana = [
  { id: 1, nombre: 'Lunes' }, { id: 2, nombre: 'Martes' }, { id: 3, nombre: 'Miercoles' },
  { id: 4, nombre: 'Jueves' }, { id: 5, nombre: 'Viernes' }, { id: 6, nombre: 'Sabado' }, { id: 7, nombre: 'Domingo' }
];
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

function byId(id) { return document.getElementById(id); }
function bindEvent(id, eventName, handler) {
  const el = byId(id);
  if (!el) return;
  el.addEventListener(eventName, handler);
}

const modalTextoEl = document.getElementById('modalTexto');
const modalTexto = (modalTextoEl && window.bootstrap && window.bootstrap.Modal)
  ? new bootstrap.Modal(modalTextoEl)
  : null;
const modalCredencialesEl = document.getElementById('modalCredenciales');
const modalCredenciales = (modalCredencialesEl && window.bootstrap && window.bootstrap.Modal)
  ? new bootstrap.Modal(modalCredencialesEl)
  : null;
const modalRestriccionesEl = document.getElementById('modalRestricciones');
const modalRestricciones = (modalRestriccionesEl && window.bootstrap && window.bootstrap.Modal)
  ? new bootstrap.Modal(modalRestriccionesEl)
  : null;

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute('content') : null;
}

function showUiError(title, message, details = '') {
  if (typeof window.showAppError === 'function') {
    window.showAppError({ title, message, details });
    return;
  }
  alert(`${title}: ${message}`);
}

function getOrCreateToastContainer() {
  let container = byId('appToastContainer');
  if (container) return container;

  container = document.createElement('div');
  container.id = 'appToastContainer';
  container.className = 'toast-container position-fixed top-0 end-0 p-3';
  container.style.zIndex = '1080';
  container.setAttribute('aria-live', 'polite');
  container.setAttribute('aria-atomic', 'true');
  document.body.appendChild(container);
  return container;
}

function showUiSuccess(message, title = 'Operacion completada') {
  const text = String(message || '').trim();
  if (!text) return;

  if (!(window.bootstrap && window.bootstrap.Toast)) {
    // Fallback no bloqueante si Bootstrap Toast no esta disponible.
    console.info(`${title}: ${text}`);
    return;
  }

  const container = getOrCreateToastContainer();
  const toastEl = document.createElement('div');
  toastEl.className = 'toast border-0 text-bg-success';
  toastEl.setAttribute('role', 'status');
  toastEl.setAttribute('aria-live', 'polite');
  toastEl.setAttribute('aria-atomic', 'true');
  toastEl.innerHTML = `
    <div class="d-flex align-items-center">
      <div class="toast-body">
        <strong class="me-2">${title}</strong>${text}
      </div>
      <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Cerrar"></button>
    </div>
  `;

  container.appendChild(toastEl);
  const toast = new bootstrap.Toast(toastEl, { delay: 2800, autohide: true });
  toastEl.addEventListener('hidden.bs.toast', () => {
    toastEl.remove();
  });
  toast.show();
}

function notifyAndReload(title, message, delayMs = 1400) {
  showUiError(title, message);
  setTimeout(() => {
    window.location.reload();
  }, delayMs);
}

async function fetchJson(url, options = {}) {
  try {
    // Add CSRF token to headers for mutations (POST, PUT, DELETE, PATCH)
    if (['POST', 'PUT', 'DELETE', 'PATCH'].includes((options.method || 'GET').toUpperCase())) {
      const csrfToken = getCsrfToken();
      if (csrfToken) {
        if (!options.headers) options.headers = {};
        options.headers['X-CSRF-Token'] = csrfToken;
      }
    }

    const response = await fetch(url, options);
    const contentType = response.headers.get('content-type') || '';
    let json = null;

    if (contentType.includes('application/json')) {
      json = await response.json();
    }

    if (!response.ok || (json && json.status === 'error')) {
      const err = new Error((json && (json.message || json.error)) || `Error ${response.status}`);
      err.status = response.status;
      err.errorCode = json && (json.error_code || json.errorCode);
      err.requestId = json && (json.request_id || json.requestId);
      err.details = json && json.details;
      if (!options._silentDenied && (response.status === 401 || response.status === 403)) {
        if (typeof window.showApiError === 'function') {
          window.showApiError(json || {}, {
            title: 'Permisos insuficientes',
            message: 'No tienes permisos para ejecutar esta accion o tu sesion cambio.'
          });
        } else {
          showUiError('Permisos insuficientes', 'No tienes permisos para ejecutar esta accion o tu sesion cambio.');
        }
      }
      throw err;
    }

    if (!json) {
      const err = new Error(`Respuesta invalida del servidor (${response.status})`);
      err.status = response.status;
      throw err;
    }

    return json;
  } catch (err) { throw err; }
}

async function cargarTodo() {
  const [r, p, l, f, u] = await Promise.all([
    fetchJson('/admin/api/roles'),
    fetchJson('/admin/api/permisos'),
    fetchJson('/admin/api/lugares'),
    fetchJson('/admin/api/franjas'),
    fetchJson('/admin/api/unidades')
  ]);
  roles = r.data || [];
  permisos = p.data || [];
  lugares = l.data || [];
  franjas = f.data || [];
  unidadesFuncionales = (u.data || []).map((x) => ({
    id: Number(x.id),
    nombre: x.nombre
  })).filter((x) => Number.isFinite(x.id));
  renderMatrizPermisos();
  renderLugares();
  renderFranjas();
  renderDiasSemanaSelects();

  try {
    const w = await fetchJson('/admin/api/solicitud-ventana');
    solicitudVentana = w.data || null;
  } catch (e) { solicitudVentana = null; }
  renderSolicitudVentana();

  try {
    const a = await fetchJson('/admin/api/administradores', { _silentDenied: true });
    administradores = a.data || [];
    const u = await fetchJson('/admin/api/usuarios-credenciales', { _silentDenied: true });
    usuariosCredenciales = u.data || [];
    byId('adminUsersSection')?.classList.remove('d-none');
  } catch (e) {
    administradores = [];
    usuariosCredenciales = [];
    byId('adminUsersSection')?.classList.add('d-none');
  }
  renderAdmins();
  renderUsuariosCredenciales();

  try {
    const ur = await fetchJson('/admin/api/usuarios-restricciones', { _silentDenied: true });
    usuariosRestricciones = ur.data || [];
    byId('userRestrictionsSection')?.classList.remove('d-none');
  } catch (e) {
    usuariosRestricciones = [];
    byId('userRestrictionsSection')?.classList.add('d-none');
  }
  renderUsuariosRestricciones();
}

function renderDiasSemanaSelects() {
  const inicio = document.getElementById('solDiaInicio');
  const fin = document.getElementById('solDiaFin');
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
  const resumen = document.getElementById('solVentanaResumen');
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
  const inicio = document.getElementById('solDiaInicio');
  const fin = document.getElementById('solDiaFin');
  const horaInicio = document.getElementById('solHoraInicio');
  const horaFin = document.getElementById('solHoraFin');
  const habilitado = document.getElementById('solHabilitado');
  const fechaCierre = document.getElementById('solFechaCierre');
  if (!solicitudVentana) {
    inicio.value = '1';
    fin.value = '7';
    if (horaInicio) horaInicio.value = '00:00';
    if (horaFin) horaFin.value = '23:59';
    habilitado.checked = true;
    fechaCierre.value = '';
    renderResumenVentanaSolicitud();
    return;
  }
  inicio.value = String(solicitudVentana.dia_inicio || 1);
  fin.value = String(solicitudVentana.dia_fin || 7);
  if (horaInicio) horaInicio.value = solicitudVentana.hora_inicio || '00:00';
  if (horaFin) horaFin.value = solicitudVentana.hora_fin || '23:59';
  habilitado.checked = !!solicitudVentana.habilitado;
  fechaCierre.value = solicitudVentana.fecha_cierre || '';
  renderResumenVentanaSolicitud(solicitudVentana, { isDraft: false });
}

function renderAdmins() {
  const tbody = byId('tbodyAdmins');
  if (!tbody) return;
  tbody.innerHTML = administradores.map(a => `
    <tr>
      <td>${a.usuario}</td>
      <td>${a.email || '-'}</td>
      <td>${(a.roles || []).map(r => `<span class="badge bg-secondary me-1">${r.codigo}</span>`).join('')}</td>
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
      <td>${u.nombre} ${u.apellido}</td>
      <td>${u.email}</td>
      <td>${(u.roles || []).map(r => `<span class="badge bg-secondary me-1">${r.codigo}</span>`).join('')}</td>
      <td>${u.activo ? '<span class="badge bg-success">Activo</span>' : '<span class="badge bg-danger">Inactivo</span>'}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editCredenciales('usuario', ${u.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delUsuarioCred(${u.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>
  `).join('') || '<tr><td colspan="5" class="text-muted">Sin usuarios con credenciales</td></tr>';
}

function renderUsuariosRestricciones() {
  const tbody = byId('tbodyUsuariosRestricciones');
  if (!tbody) return;

  tbody.innerHTML = usuariosRestricciones.map((u) => {
    const unidades = Array.isArray(u.unidades) && u.unidades.length
      ? u.unidades.map((x) => `<span class="badge bg-info text-dark me-1">${x}</span>`).join('')
      : '<span class="text-muted">Sin asignar</span>';

    return `
      <tr>
        <td>${u.nombre || '-'}</td>
        <td>${u.email || '-'}</td>
        <td>${unidades}</td>
        <td>
          <button class="btn btn-sm btn-outline-primary" onclick="editUsuarioRestricciones(${u.usuario_id})" title="Asignar o editar unidades">
            <i class="bi bi-sliders"></i>
          </button>
          <button class="btn btn-sm btn-outline-danger" onclick="delUsuarioRestricciones(${u.usuario_id})" title="Quitar todas las restricciones">
            <i class="bi bi-x-circle"></i>
          </button>
        </td>
      </tr>
    `;
  }).join('') || '<tr><td colspan="4" class="text-muted">Sin usuarios operativos</td></tr>';
}

function renderRestriccionesUnidadChecks(selectedIds = []) {
  const box = byId('restricUnidadesChecks');
  if (!box) return;

  const selected = new Set((selectedIds || []).map((x) => Number(x)).filter((x) => Number.isFinite(x)));
  box.innerHTML = (unidadesFuncionales || []).map((u) => `
    <label class="d-block mb-1">
      <input type="checkbox" class="restric-unidad-check" value="${u.id}" ${selected.has(u.id) ? 'checked' : ''}> ${u.nombre}
    </label>
  `).join('') || '<span class="text-muted">No hay unidades funcionales disponibles</span>';
}

async function openRestriccionesModal(usuarioId) {
  if (!modalRestricciones) {
    console.warn('Modal de restricciones no disponible en esta vista.');
    return;
  }

  const u = (usuariosRestricciones || []).find((x) => Number(x.usuario_id) === Number(usuarioId));
  if (!u) {
    showUiError('Usuario no disponible', 'Usuario no encontrado en la lista actual.');
    return;
  }

  const detalle = await fetchJson(`/admin/api/usuarios-restricciones/${usuarioId}`);
  const selectedIds = ((detalle.data && detalle.data.unidades) || []).map((x) => Number(x.unidad_id));

  byId('restricUsuarioId').value = String(usuarioId);
  byId('restricUsuarioNombre').value = `${u.nombre || ''}${u.email ? ` (${u.email})` : ''}`.trim();
  renderRestriccionesUnidadChecks(selectedIds);
  modalRestricciones.show();
}

function renderCredencialesRoleChecks(selectedIds = []) {
  const box = byId('credencialesRolesChecks');
  if (!box) return;
  const selected = new Set(selectedIds);
  box.innerHTML = (roles || []).map(r => `
    <label class="d-block mb-1">
      <input type="checkbox" class="credenciales-role-check" value="${r.id}" ${selected.has(r.id) ? 'checked' : ''}> ${r.codigo} - ${r.nombre}
    </label>
  `).join('') || '<span class="text-muted">No hay roles disponibles</span>';
}

function openCredencialesModal(tipo, data = null) {
  if (!modalCredenciales) {
    console.warn('Modal de credenciales no disponible en esta vista.');
    return;
  }
  const isEdit = !!data;
  const isAdmin = tipo === 'admin';

  let title = isAdmin ? (isEdit ? 'Editar administrador' : 'Nuevo administrador')
                      : (isEdit ? 'Editar credenciales de usuario' : 'Crear credenciales de usuario');
  document.getElementById('modalCredencialesTitle').textContent = title;

  document.getElementById('credencialesTipo').value = tipo;
  document.getElementById('credencialesId').value = data?.id || '';

  document.getElementById('adminFields').classList.toggle('d-none', !isAdmin);
  document.getElementById('usuarioFields').classList.toggle('d-none', isAdmin);

  if (isAdmin) {
    document.getElementById('credencialesUsuario').value = data?.usuario || '';
  } else {
    document.getElementById('credencialesNombre').value = data?.nombre || '';
    document.getElementById('credencialesApellido').value = data?.apellido || '';
  }

  document.getElementById('credencialesEmail').value = data?.email || '';
  document.getElementById('credencialesActivo').checked = data?.activo ?? true;
  document.getElementById('credencialesPassword').value = '';
  document.getElementById('credencialesPassword').required = !isEdit;
  document.getElementById('credencialesPasswordHelp').textContent = isEdit
    ? 'Minimo 8 caracteres. Deja en blanco para no cambiar.'
    : 'Minimo 8 caracteres.';

  renderCredencialesRoleChecks((data?.roles || []).map(r => r.id));
  modalCredenciales.show();
}

function _permActionClass(action) {
  const normalized = String(action || '').toLowerCase();
  if (normalized === 'view') return 'rbac-perm-view';
  if (normalized === 'create') return 'rbac-perm-create';
  if (normalized === 'edit') return 'rbac-perm-edit';
  if (normalized === 'delete') return 'rbac-perm-delete';
  return 'rbac-perm-other';
}

function _updateRoleCounter(rolId) {
  const row = document.querySelector(`#matrizBody tr[data-rol-id="${rolId}"]`);
  if (!row) return;

  const checkedNow = row.querySelectorAll('.mx-perm:checked').length;
  const initialVisible = parseInt(row.dataset.initialVisibleChecked || '0', 10);
  const baseTotal = parseInt(row.dataset.basePermCount || '0', 10);
  const total = Math.max(0, baseTotal - initialVisible + checkedNow);

  const badge = row.querySelector('.rbac-role-count');
  if (badge) badge.textContent = `${total} permisos activos`;
}

function renderMatrizPermisos() {
  const filtro = (document.getElementById('filtroRoles')?.value || '').toLowerCase();
  const filtroAccion = (document.getElementById('filtroAccionPermiso')?.value || 'all').toLowerCase();
  const thead = document.getElementById('matrizHead');
  const tbody = document.getElementById('matrizBody');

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
              <div class="fw-semibold small lh-sm text-truncate" title="${rol.nombre}">${rol.nombre}</div>
              <div class="rbac-role-code text-truncate">${rol.codigo}</div>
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

async function guardarPermisosRol(rolId) {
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
    }
  } catch (e) {
    if (e.status === 403) {
      notifyAndReload('Permisos insuficientes', 'No tienes permiso para editar roles. Si te lo revocaste, vuelve a iniciar sesion con una cuenta autorizada.');
      return;
    }
    showUiError('Error guardando permisos', e.message || 'No fue posible guardar los permisos del rol.');
  }
}

function renderLugares() {
  const tbody = byId('tbodyLugares');
  if (!tbody) return;
  tbody.innerHTML = lugares.map(l => `
    <tr>
      <td>${l.nombre}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editLugar(${l.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delLugar(${l.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>`).join('') || '<tr><td colspan="2" class="text-muted">Sin lugares</td></tr>';
}

function renderFranjas() {
  const tbody = byId('tbodyFranjas');
  if (!tbody) return;
  tbody.innerHTML = franjas.map(f => `
    <tr>
      <td>${f.label}</td>
      <td>${f.hora_inicio} - ${f.hora_fin}</td>
      <td>
        <button class="btn btn-sm btn-outline-primary" onclick="editFranja(${f.id})"><i class="bi bi-pencil"></i></button>
        <button class="btn btn-sm btn-outline-danger" onclick="delFranja(${f.id})"><i class="bi bi-trash"></i></button>
      </td>
    </tr>`).join('') || '<tr><td colspan="3" class="text-muted">Sin franjas</td></tr>';
}

function attachTextFilter(inputId, tbodyId) {
  const input = document.getElementById(inputId);
  if (!input) return;
  input.addEventListener('input', () => {
    const q = input.value.toLowerCase();
    document.querySelectorAll(`#${tbodyId} tr`).forEach(row => {
      row.classList.toggle('d-none', !!q && !row.textContent.toLowerCase().includes(q));
    });
  });
}

const _sortState = {};
function attachSortHeaders(tableId) {
  const table = document.getElementById(tableId);
  if (!table) return;
  table.querySelectorAll('th.sortable-col').forEach(th => {
    th.addEventListener('click', () => {
      const col = parseInt(th.dataset.col, 10);
      const key = `${tableId}:${col}`;
      const asc = _sortState[key] !== true;
      _sortState[key] = asc;
      table.querySelectorAll('th.sortable-col .sort-icon').forEach(ic => ic.textContent = '\u2195');
      th.querySelector('.sort-icon').textContent = asc ? '\u2191' : '\u2193';
      const tbody = table.querySelector('tbody');
      Array.from(tbody.querySelectorAll('tr'))
        .sort((a, b) => {
          const va = (a.querySelectorAll('td')[col]?.textContent || '').trim();
          const vb = (b.querySelectorAll('td')[col]?.textContent || '').trim();
          return asc
            ? va.localeCompare(vb, 'es', { sensitivity: 'base' })
            : vb.localeCompare(va, 'es', { sensitivity: 'base' });
        })
        .forEach(r => tbody.appendChild(r));
    });
  });
}

function openModal(tipo, title, data = {}) {
  if (!modalTexto) {
    console.warn('Modal de texto no disponible en esta vista.');
    return;
  }
  document.getElementById('modalTextoTitle').textContent = title;
  document.getElementById('textoTipo').value = tipo;
  document.getElementById('textoId').value = data.id || '';
  document.getElementById('textoCodigo').value = data.codigo || '';
  document.getElementById('textoNombre').value = data.nombre || data.label || '';
  document.getElementById('franjaInicio').value = data.hora_inicio || '';
  document.getElementById('franjaFin').value = data.hora_fin || '';
  document.getElementById('textoCodigo').parentElement.classList.toggle('d-none', tipo !== 'rol');
  document.getElementById('franjaFields').classList.toggle('d-none', tipo !== 'franja');
  modalTexto.show();
}

window.editRol = function(id) { const r = roles.find(x => x.id === id); if (r) openModal('rol', 'Editar rol', r); };
window.delRol = async function(id) {
  if (!confirm('Eliminar rol?')) return;
  await fetchJson(`/admin/api/roles/${id}`, { method: 'DELETE' });
  await cargarTodo();
};
window.editLugar = function(id) { const l = lugares.find(x => x.id === id); if (l) openModal('lugar', 'Editar lugar', l); };
window.delLugar = async function(id) { if (!confirm('Eliminar lugar?')) return; await fetchJson(`/admin/api/lugares/${id}`, { method: 'DELETE' }); await cargarTodo(); };
window.editFranja = function(id) { const f = franjas.find(x => x.id === id); if (f) openModal('franja', 'Editar franja', f); };
window.delFranja = async function(id) { if (!confirm('Eliminar franja?')) return; await fetchJson(`/admin/api/franjas/${id}`, { method: 'DELETE' }); await cargarTodo(); };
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
  await fetchJson(`/admin/api/administradores/${id}`, { method: 'DELETE' });
  await cargarTodo();
};
window.delUsuarioCred = async function(id) {
  const u = usuariosCredenciales.find(x => x.id === id);
  if (!u) return;
  if (!confirm(`Eliminar credenciales de ${u.email}? Esta accion no se puede deshacer.`)) return;
  await fetchJson(`/admin/api/usuarios-credenciales/${id}`, { method: 'DELETE' });
  await cargarTodo();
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
  await fetchJson(`/admin/api/usuarios-restricciones/${usuarioId}`, { method: 'DELETE' });
  await cargarTodo();
  showUiSuccess('Restricciones eliminadas.');
};

bindEvent('btnNuevoRol', 'click', () => openModal('rol', 'Nuevo rol'));
bindEvent('btnNuevoLugar', 'click', () => openModal('lugar', 'Nuevo lugar'));
bindEvent('btnNuevaFranja', 'click', () => openModal('franja', 'Nueva franja'));
bindEvent('btnNuevoAdmin', 'click', () => openCredencialesModal('admin'));
bindEvent('btnNuevoUsuarioCred', 'click', () => openCredencialesModal('usuario'));

bindEvent('btnGuardarVentanaSolicitud', 'click', async () => {
  const saveBtn = byId('btnGuardarVentanaSolicitud');
  const dia_inicio = parseInt(document.getElementById('solDiaInicio').value, 10);
  const dia_fin = parseInt(document.getElementById('solDiaFin').value, 10);
  const hora_inicio = (document.getElementById('solHoraInicio')?.value || '00:00').trim();
  const hora_fin = (document.getElementById('solHoraFin')?.value || '23:59').trim();
  const habilitado = document.getElementById('solHabilitado').checked;
  const fecha_cierre = document.getElementById('solFechaCierre').value || null;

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
    await cargarTodo();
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

bindEvent('btnLimpiarFechaCierre', 'click', () => {
  const fecha = byId('solFechaCierre');
  if (fecha) fecha.value = '';
  updateSolicitudVentanaPreview(true);
});

bindEvent('formTextoSimple', 'submit', async (e) => {
  e.preventDefault();
  const tipo = document.getElementById('textoTipo').value;
  const id = document.getElementById('textoId').value;
  const nombre = document.getElementById('textoNombre').value.trim();
  const codigo = document.getElementById('textoCodigo').value.trim();
  let url = '', payload = {};
  if (tipo === 'rol') {
    url = id ? `/admin/api/roles/${id}` : '/admin/api/roles';
    payload = { codigo, nombre, activo: true };
  } else if (tipo === 'lugar') {
    url = id ? `/admin/api/lugares/${id}` : '/admin/api/lugares';
    payload = { nombre, activo: true };
  } else if (tipo === 'franja') {
    url = id ? `/admin/api/franjas/${id}` : '/admin/api/franjas';
    payload = {
      label: nombre,
      hora_inicio: document.getElementById('franjaInicio').value,
      hora_fin: document.getElementById('franjaFin').value,
      orden: 0, activo: true
    };
  }
  await fetchJson(url, { method: id ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
  modalTexto?.hide();
  await cargarTodo();
});

bindEvent('formCredenciales', 'submit', async (e) => {
  e.preventDefault();

  try {
    const id = document.getElementById('credencialesId').value;
    const tipo = document.getElementById('credencialesTipo').value;
    const email = document.getElementById('credencialesEmail').value.trim();
    const password = document.getElementById('credencialesPassword').value.trim();
    const activo = document.getElementById('credencialesActivo').checked;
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
      const usuario = document.getElementById('credencialesUsuario').value.trim();
      if (!usuario) {
        showUiError('Validacion', 'Usuario es obligatorio.');
        return;
      }

      if (!isEdit && !password) {
        showUiError('Validacion', 'La contrasena es obligatoria para nuevos administradores.');
        return;
      }

      if (password && password.length < 8) {
        showUiError('Validacion', 'La contrasena debe tener al menos 8 caracteres.');
        return;
      }

      url = isEdit ? `/admin/api/administradores/${id}` : '/admin/api/administradores';
      payload = { usuario, email, role_ids };
      if (isEdit) payload.activo = activo;
      if (password) payload.password = password;

    } else {
      const nombre = document.getElementById('credencialesNombre').value.trim();
      const apellido = document.getElementById('credencialesApellido').value.trim();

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
    await cargarTodo();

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

bindEvent('formRestriccionesUsuario', 'submit', async (e) => {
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

  await fetchJson(`/admin/api/usuarios-restricciones/${usuarioId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ unidad_ids })
  });

  modalRestricciones?.hide();
  await cargarTodo();
  showUiSuccess('Restricciones guardadas exitosamente.');
});

document.addEventListener('DOMContentLoaded', async () => {
  try {
    await cargarTodo();
    attachSolicitudVentanaPreviewHandlers();
    attachTextFilter('filtroAdmins', 'tbodyAdmins');
    attachTextFilter('filtroUsuariosCred', 'tbodyUsuariosCred');
    attachTextFilter('filtroUsuariosRestricciones', 'tbodyUsuariosRestricciones');
    attachTextFilter('filtroLugares', 'tbodyLugares');
    attachTextFilter('filtroFranjas', 'tbodyFranjas');
    attachSortHeaders('tablaAdmins');
    attachSortHeaders('tablaUsuariosCred');
    attachSortHeaders('tablaUsuariosRestricciones');
    attachSortHeaders('tablaLugares');
    attachSortHeaders('tablaFranjas');
    document.getElementById('filtroRoles')?.addEventListener('input', renderMatrizPermisos);
    document.getElementById('filtroAccionPermiso')?.addEventListener('change', renderMatrizPermisos);
  } catch (e) {
    showUiError('Error cargando configuracion', 'No fue posible cargar la pantalla de configuracion.', e.message);
  }
});
