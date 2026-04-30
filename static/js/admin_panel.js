let unidades = [];
let areas = [];
let actividades = [];

const gestionModalEl = document.getElementById('gestionModal');
const unidadModalEl = document.getElementById('unidadModal');
const catalogoModalEl = document.getElementById('catalogoModal');

const gestionModal = new bootstrap.Modal(gestionModalEl);
const unidadModal = new bootstrap.Modal(unidadModalEl);
const catalogoModal = new bootstrap.Modal(catalogoModalEl);

function apiData(json) {
    return json && json.data ? json.data : [];
}

async function fetchJson(url, options = {}) {
    const response = await fetch(url, options);
    const json = await response.json();
    if (!response.ok || json.status === 'error') {
        throw new Error(json.message || 'Error de servidor');
    }
    return json;
}

function fillUnidadSelect() {
    return null;
}

function renderUnidades() {
    const tbody = document.getElementById('tbodyUnidades');
    if (!unidades.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted py-3">No hay unidades registradas</td></tr>';
        return;
    }

    tbody.innerHTML = unidades.map(u => `
        <tr>
            <td>${u.id}</td>
            <td><strong>${u.nombre}</strong></td>
            <td>${u.descripcion || '<span class="text-muted">Sin descripción</span>'}</td>
            <td>
                <button class="btn btn-sm btn-outline-primary" onclick="editarUnidad(${u.id})"><i class="bi bi-pencil"></i></button>
                <button class="btn btn-sm btn-outline-danger" onclick="eliminarUnidad(${u.id})"><i class="bi bi-trash"></i></button>
            </td>
        </tr>
    `).join('');
}

function renderAreasAdmin() {
    const tbody = document.getElementById('tbodyAreasAdmin');
    if (!areas.length) {
        tbody.innerHTML = '<tr><td colspan="3" class="text-center text-muted py-3">No hay áreas registradas</td></tr>';
        return;
    }

    tbody.innerHTML = areas.map(a => `
        <tr>
            <td>${a.id}</td>
            <td><strong>${a.nombre}</strong></td>
            <td>
                <button class="btn btn-sm btn-outline-primary" onclick="editarArea(${a.id})"><i class="bi bi-pencil"></i></button>
                <button class="btn btn-sm btn-outline-danger" onclick="eliminarArea(${a.id})"><i class="bi bi-trash"></i></button>
            </td>
        </tr>
    `).join('');
}

function renderActividadesAdmin() {
    const tbody = document.getElementById('tbodyActividadesAdmin');
    if (!actividades.length) {
        tbody.innerHTML = '<tr><td colspan="3" class="text-center text-muted py-3">No hay actividades registradas</td></tr>';
        return;
    }

    tbody.innerHTML = actividades.map(a => `
        <tr>
            <td>${a.id}</td>
            <td><strong>${a.nombre}</strong></td>
            <td>
                <button class="btn btn-sm btn-outline-primary" onclick="editarActividad(${a.id})"><i class="bi bi-pencil"></i></button>
                <button class="btn btn-sm btn-outline-danger" onclick="eliminarActividad(${a.id})"><i class="bi bi-trash"></i></button>
            </td>
        </tr>
    `).join('');
}

async function cargarCatalogos() {
    const [u, a, act] = await Promise.all([
        fetchJson('/admin/api/unidades'),
        fetchJson('/admin/api/areas'),
        fetchJson('/admin/api/actividades')
    ]);

    unidades = apiData(u);
    areas = apiData(a);
    actividades = apiData(act);

    fillUnidadSelect();
    renderUnidades();
    renderAreasAdmin();
    renderActividadesAdmin();
}

gestionModalEl.addEventListener('show.bs.modal', async () => {
    try {
        await cargarCatalogos();
    } catch (e) {
        alert(e.message);
    }
});

document.getElementById('btnNuevaUnidad').addEventListener('click', () => {
    document.getElementById('unidadModalTitle').textContent = 'Nueva Unidad';
    document.getElementById('unidadId').value = '';
    document.getElementById('unidadNombre').value = '';
    document.getElementById('unidadDescripcion').value = '';
    unidadModal.show();
});

document.getElementById('btnNuevaArea').addEventListener('click', () => {
    document.getElementById('catalogoModalTitle').textContent = 'Nueva área';
    document.getElementById('catalogoTipo').value = 'areas';
    document.getElementById('catalogoId').value = '';
    document.getElementById('catalogoNombre').value = '';
    catalogoModal.show();
});

document.getElementById('btnNuevaActividad').addEventListener('click', () => {
    document.getElementById('catalogoModalTitle').textContent = 'Nueva Actividad';
    document.getElementById('catalogoTipo').value = 'actividades';
    document.getElementById('catalogoId').value = '';
    document.getElementById('catalogoNombre').value = '';
    catalogoModal.show();
});

window.editarUnidad = function(id) {
    const unidad = unidades.find(u => u.id === id);
    if (!unidad) return;

    document.getElementById('unidadModalTitle').textContent = 'Editar Unidad';
    document.getElementById('unidadId').value = unidad.id;
    document.getElementById('unidadNombre').value = unidad.nombre;
    document.getElementById('unidadDescripcion').value = unidad.descripcion || '';
    unidadModal.show();
};

window.eliminarUnidad = async function(id) {
    if (!confirm('Se eliminará la unidad. ¿Desea continuar?')) return;
    try {
        await fetchJson(`/admin/api/unidades/${id}`, { method: 'DELETE' });
        await cargarCatalogos();
    } catch (e) {
        alert(e.message);
    }
};

window.editarArea = function(id) {
    const area = areas.find(a => a.id === id);
    if (!area) return;

    document.getElementById('catalogoModalTitle').textContent = 'Editar área';
    document.getElementById('catalogoTipo').value = 'areas';
    document.getElementById('catalogoId').value = area.id;
    document.getElementById('catalogoNombre').value = area.nombre;
    catalogoModal.show();
};

window.eliminarArea = async function(id) {
    if (!confirm('¿Desea eliminar esta área?')) return;
    try {
        await fetchJson(`/admin/api/areas/${id}`, { method: 'DELETE' });
        await cargarCatalogos();
    } catch (e) {
        alert(e.message);
    }
};

window.editarActividad = function(id) {
    const actividad = actividades.find(a => a.id === id);
    if (!actividad) return;

    document.getElementById('catalogoModalTitle').textContent = 'Editar Actividad';
    document.getElementById('catalogoTipo').value = 'actividades';
    document.getElementById('catalogoId').value = actividad.id;
    document.getElementById('catalogoNombre').value = actividad.nombre;
    catalogoModal.show();
};

window.eliminarActividad = async function(id) {
    if (!confirm('Desea eliminar esta actividad?')) return;
    try {
        await fetchJson(`/admin/api/actividades/${id}`, { method: 'DELETE' });
        await cargarCatalogos();
    } catch (e) {
        alert(e.message);
    }
};

document.getElementById('formUnidad').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('unidadId').value;
    const payload = {
        nombre: document.getElementById('unidadNombre').value.trim(),
        descripcion: document.getElementById('unidadDescripcion').value.trim()
    };

    try {
        await fetchJson(id ? `/admin/api/unidades/${id}` : '/admin/api/unidades', {
            method: id ? 'PUT' : 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        unidadModal.hide();
        await cargarCatalogos();
    } catch (err) {
        alert(err.message);
    }
});

document.getElementById('formCatalogo').addEventListener('submit', async (e) => {
    e.preventDefault();
    const tipo = document.getElementById('catalogoTipo').value;
    const id = document.getElementById('catalogoId').value;
    const nombre = document.getElementById('catalogoNombre').value.trim();

    if (!tipo || !nombre) {
        alert('Nombre requerido');
        return;
    }

    try {
        await fetchJson(id ? `/admin/api/${tipo}/${id}` : `/admin/api/${tipo}`, {
            method: id ? 'PUT' : 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ nombre })
        });
        catalogoModal.hide();
        await cargarCatalogos();
    } catch (err) {
        alert(err.message);
    }
});

