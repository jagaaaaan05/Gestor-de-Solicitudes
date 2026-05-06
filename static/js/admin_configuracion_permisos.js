// =============================================================================
// admin_configuracion_permisos.js
// Módulo para visualización de Permisos disponibles (solo lectura)
// =============================================================================

// Usar funciones centralizadas desde admin_configuracion_base.js
const { byId, escapeHtml, getCsrfToken, showUiError, fetchJson } = window.AdminConfigCommon;

let permisos = [];

// ===== RENDER FUNCTIONS =====

function renderPermisos() {
  const tbody = byId('tbodyPermisos');
  if (!tbody) return;

  if (!permisos.length) {
    tbody.innerHTML = '<tr><td colspan="4" class="text-muted p-3 text-center">Sin permisos disponibles</td></tr>';
    return;
  }

  const rows = [];
  for (const modulo of permisos) {
    const modNombre = escapeHtml(modulo.nombre);
    const modCodigo = escapeHtml(modulo.codigo);
    const permList = modulo.permisos || [];

    if (!permList.length) {
      rows.push(`
        <tr>
          <td>${modNombre}</td>
          <td colspan="3" class="text-muted">Sin permisos</td>
        </tr>
      `);
    } else {
      permList.forEach((perm, idx) => {
        const badgeColor = {
          'view': 'bg-light',
          'create': 'bg-info bg-opacity-10',
          'edit': 'bg-warning bg-opacity-10',
          'delete': 'bg-danger bg-opacity-10'
        }[perm.accion] || 'bg-light';

        rows.push(`
          <tr>
            ${idx === 0 ? `<td rowspan="${permList.length}">${modNombre}</td>` : ''}
            <td><code>${escapeHtml(perm.codigo || '-')}</code></td>
            <td><span class="badge ${badgeColor}">${escapeHtml(perm.accion)}</span></td>
            <td>${escapeHtml(perm.descripcion || '-')}</td>
          </tr>
        `);
      });
    }
  }

  tbody.innerHTML = rows.join('');
}

// ===== DATA LOADING =====

async function cargarDatos() {
  try {
    const permisosData = await fetchJson('/admin/api/permisos');
    permisos = permisosData.data || [];
    renderPermisos();
  } catch (e) {
    showUiError('Error cargando permisos', e.message);
  }
}

// ===== INITIALIZATION =====

document.addEventListener('DOMContentLoaded', () => {
  cargarDatos();
});
