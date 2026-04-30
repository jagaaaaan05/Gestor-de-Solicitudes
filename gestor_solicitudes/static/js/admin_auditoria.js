async function fetchJson(url, options = {}) {
    const response = await fetch(url, options);
    const contentType = response.headers.get('content-type') || '';
    const json = contentType.includes('application/json') ? await response.json() : null;
    if (!response.ok || (json && json.status === 'error')) {
        const err = new Error((json && json.message) || `Error ${response.status}`);
        err.status = response.status;
        throw err;
    }
    if (!json) throw new Error(`Respuesta invalida del servidor (${response.status})`);
    return json;
}

function showUiError(message) {
    if (typeof window.showAppError === 'function') {
        window.showAppError({
            title: 'Error consultando auditoria',
            message: message || 'No fue posible cargar los eventos de auditoria.'
        });
        return;
    }
    alert(message || 'No fue posible cargar los eventos de auditoria.');
}

function escaparHtml(texto) {
    const div = document.createElement('div');
    div.innerText = texto == null ? '' : String(texto);
    return div.innerHTML;
}

async function cargarAuditoria() {
    const params = new URLSearchParams();
    const fechaDesde = document.getElementById('fechaDesde').value;
    const fechaHasta = document.getElementById('fechaHasta').value;
    const accion = document.getElementById('accion').value.trim();
    const entidad = document.getElementById('entidad').value.trim();
    const actor = document.getElementById('actor').value.trim();
    const limit = document.getElementById('limit').value;

    if (fechaDesde) params.append('fecha_desde', fechaDesde);
    if (fechaHasta) params.append('fecha_hasta', fechaHasta);
    if (accion) params.append('accion', accion);
    if (entidad) params.append('entidad', entidad);
    if (actor) params.append('actor', actor);
    if (limit) params.append('limit', limit);

    const json = await fetchJson(`/admin/api/auditoria?${params.toString()}`);
    const items = json.data || [];

    const tbody = document.querySelector('#tablaAuditoria tbody');
    if (!items.length) {
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-muted py-3">Sin resultados</td></tr>';
        return;
    }

    tbody.innerHTML = items.map(item => `
        <tr>
            <td>${item.id}</td>
            <td>${escaparHtml(item.created_at || '')}</td>
            <td>${escaparHtml(item.actor || 'N/A')}</td>
            <td><span class="badge bg-light text-dark">${escaparHtml(item.accion || '')}</span></td>
            <td>${escaparHtml(item.entidad || '')}</td>
            <td>${escaparHtml(item.entidad_id || '')}</td>
            <td>${escaparHtml(item.ip || '')}</td>
            <td><small>${escaparHtml(item.payload_json || '')}</small></td>
        </tr>
    `).join('');
}

document.getElementById('btnBuscar').addEventListener('click', async () => {
    try {
        await cargarAuditoria();
    } catch (e) {
        showUiError(e.message);
    }
});

document.getElementById('btnLimpiar').addEventListener('click', async () => {
    document.getElementById('fechaDesde').value = '';
    document.getElementById('fechaHasta').value = '';
    document.getElementById('accion').value = '';
    document.getElementById('entidad').value = '';
    document.getElementById('actor').value = '';
    document.getElementById('limit').value = '200';
    try {
        await cargarAuditoria();
    } catch (e) {
        showUiError(e.message);
    }
});

document.addEventListener('DOMContentLoaded', async () => {
    try {
        await cargarAuditoria();
    } catch (e) {
        showUiError(e.message);
    }
});

