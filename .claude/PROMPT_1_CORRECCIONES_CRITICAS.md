# PROMPT 1: CORRECCIONES CRÍTICAS - Refactorización de Código Base

**Prioridad:** MÁXIMA | **Duración estimada:** 4-5 horas  
**Objetivo:** Eliminar duplicación de código y fortalecer validaciones

---

## 📋 CONTEXTO

Se ha identificado que TODOS los módulos JavaScript de configuración (`admin_configuracion_*.js`) contienen las mismas funciones duplicadas:

- `escapeHtml()` - 7 líneas
- `getCsrfToken()` - 3 líneas
- `showUiError()` - 6 líneas
- `getOrCreateToastContainer()` - 12 líneas
- `showUiSuccess()` - 27 líneas
- `fetchJson()` - 45 líneas (con error handling completo)

**Total duplicado:** ~2,000 líneas en 5 archivos

Además, las validaciones de datos (emails, horas, códigos) SOLO existen en frontend (JavaScript), lo que permite que usuarios avisados hagan bypass.

---

## 🎯 TAREAS ESPECÍFICAS

### TAREA 1: Crear Archivo Base Centralizado (1 hora)

**Crear:** `static/js/admin_configuracion_base.js`

**Contenido:**

```javascript
/**
 * admin_configuracion_base.js
 * Funciones compartidas entre todos los módulos de configuración
 * Versión centralizada para evitar duplicación
 */

window.AdminConfigCommon = {
  // ===== DOM HELPERS =====
  
  byId(id) {
    return document.getElementById(id);
  },

  // ===== SECURITY: XSS PREVENTION =====
  
  escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  },

  // ===== SECURITY: CSRF TOKEN =====
  
  getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : null;
  },

  // ===== UI: ERROR HANDLING =====
  
  showUiError(title, message, details = '') {
    if (typeof window.showAppError === 'function') {
      window.showAppError({ title, message, details });
      return;
    }
    console.error(`${title}: ${message}`, details);
    alert(`${title}: ${message}`);
  },

  // ===== UI: SUCCESS NOTIFICATIONS =====
  
  getOrCreateToastContainer() {
    let container = this.byId('appToastContainer');
    if (container) return container;

    container = document.createElement('div');
    container.id = 'appToastContainer';
    container.className = 'toast-container position-fixed top-0 end-0 p-3';
    container.style.zIndex = '1080';
    container.setAttribute('aria-live', 'polite');
    container.setAttribute('aria-atomic', 'true');
    document.body.appendChild(container);
    return container;
  },

  showUiSuccess(message, title = 'Operacion completada') {
    const text = String(message || '').trim();
    if (!text) return;

    if (!(window.bootstrap && window.bootstrap.Toast)) {
      console.info(`${title}: ${text}`);
      return;
    }

    const container = this.getOrCreateToastContainer();
    const toastEl = document.createElement('div');
    toastEl.className = 'toast border-0 text-bg-success';
    toastEl.setAttribute('role', 'alert');
    toastEl.setAttribute('aria-live', 'assertive');
    toastEl.setAttribute('aria-atomic', 'true');
    toastEl.innerHTML = `
      <div class="toast-header">
        <strong class="me-auto">${this.escapeHtml(title)}</strong>
        <button type="button" class="btn-close" data-bs-dismiss="toast"></button>
      </div>
      <div class="toast-body">${this.escapeHtml(text)}</div>
    `;
    container.appendChild(toastEl);
    const toast = new window.bootstrap.Toast(toastEl, { delay: 2500 });
    toast.show();
    setTimeout(() => toastEl.remove(), 3500);
  },

  // ===== API: FETCH WITH ERROR HANDLING =====
  
  async fetchJson(url, options = {}) {
    try {
      // Agregar CSRF token en mutaciones
      if (['POST', 'PUT', 'DELETE', 'PATCH'].includes((options.method || 'GET').toUpperCase())) {
        const csrfToken = this.getCsrfToken();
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

      // Validar respuesta
      if (!response.ok || (json && json.status === 'error')) {
        const err = new Error((json && (json.message || json.error)) || `Error ${response.status}`);
        err.status = response.status;
        err.errorCode = json && (json.error_code || json.errorCode);
        err.requestId = json && (json.request_id || json.requestId);
        err.details = json && json.details;
        
        // Manejo especial de 401/403
        if (!options._silentDenied && (response.status === 401 || response.status === 403)) {
          if (typeof window.showApiError === 'function') {
            window.showApiError(json || {}, {
              title: 'Permisos insuficientes',
              message: 'No tienes permisos para ejecutar esta accion o tu sesion cambio.'
            });
          } else {
            this.showUiError('Permisos insuficientes', 'No tienes permisos para ejecutar esta accion o tu sesion cambio.');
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
    } catch (err) {
      throw err;
    }
  },

  // ===== VALIDATION: CLIENT-SIDE (para UX, no seguridad) =====
  
  validarEmail(email) {
    // Simple check, validación real en backend
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  },

  validarHoraEnPunto(hora) {
    return /^([01]?\d|2[0-3]):00$/.test(hora);
  },

  validarCodigoRol(codigo) {
    // Alfanuméricos, guiones, puntos y underscores
    return /^[A-Za-z0-9_.-]{2,64}$/.test(codigo);
  },

  // ===== CACHING: Para reducir requests innecesarios =====
  
  cache: {
    data: {},
    timestamps: {},
    CACHE_TTL: 5 * 60 * 1000, // 5 minutos

    set(key, value) {
      this.data[key] = value;
      this.timestamps[key] = Date.now();
    },

    get(key) {
      const now = Date.now();
      const cached = this.data[key];
      const timestamp = this.timestamps[key] || 0;

      if (!cached || (now - timestamp) > this.CACHE_TTL) {
        delete this.data[key];
        delete this.timestamps[key];
        return null;
      }

      return cached;
    },

    clear(key) {
      if (key) {
        delete this.data[key];
        delete this.timestamps[key];
      } else {
        this.data = {};
        this.timestamps = {};
      }
    }
  }
};

// Alias para uso más cómodo
const { byId, escapeHtml, getCsrfToken, showUiError, showUiSuccess, fetchJson } = window.AdminConfigCommon;
```

**Validación:**
- Carga sin errores en consola
- `window.AdminConfigCommon` está disponible globalmente

---

### TAREA 2: Actualizar Todos los Templates (30 min)

Agregar en el `{% block extra_js %}` de CADA template, ANTES que el script específico:

```html
{% block extra_js %}
<!-- Cargar helpers comunes PRIMERO -->
<script src="{{ url_for('static', filename='js/admin_configuracion_base.js') }}"></script>
<!-- Cargar módulo específico SEGUNDO -->
<script src="{{ url_for('static', filename='js/admin_configuracion_usuarios.js') }}"></script>
{% endblock %}
```

**Templates a actualizar:**
1. `admin_configuracion_usuarios.html`
2. `admin_configuracion_roles.html`
3. `admin_configuracion_permisos.html`
4. `admin_configuracion_ajustes.html`
5. `admin_configuracion_catalogos_areas.html`
6. `admin_configuracion_catalogos_lugares.html`
7. `admin_configuracion_catalogos_franjas.html`
8. `admin_configuracion_catalogos_unidades.html`
9. `admin_configuracion_catalogos_actividades.html`

---

### TAREA 3: Refactorizar Módulos JavaScript (2 horas)

**Para cada archivo:**
1. **ELIMINAR** las funciones duplicadas (escapeHtml, getCsrfToken, etc.)
2. **REEMPLAZAR** referencias con `window.AdminConfigCommon` o destructuring
3. **MANTENER** SOLO la lógica específica del módulo

**Ejemplo de antes/después:**

```javascript
// ANTES (admin_configuracion_usuarios.js) - 500+ líneas
function escapeHtml(str) { ... } // ← ELIMINAR
function getCsrfToken() { ... } // ← ELIMINAR
function showUiError() { ... } // ← ELIMINAR
function showUiSuccess() { ... } // ← ELIMINAR
function fetchJson() { ... } // ← ELIMINAR

async function cargarAdministradores() {
  const data = await fetchJson('/api/administradores');
  // ...
}

// DESPUÉS (admin_configuracion_usuarios.js) - ~200 líneas
const { escapeHtml, fetchJson, showUiError, showUiSuccess } = window.AdminConfigCommon;

async function cargarAdministradores() {
  const data = await fetchJson('/api/administradores');
  // ...
}
```

**Archivos a refactorizar:**
1. `admin_configuracion_usuarios.js`
2. `admin_configuracion_roles.js`
3. `admin_configuracion_permisos.js`
4. `admin_configuracion_ajustes.js`
5. `admin_configuracion_catalogos.js`

**Validar después de cada cambio:**
- Abrir página en navegador (F12 → Console)
- No deben haber errores de `function not defined`
- La funcionalidad sigue siendo idéntica

---

### TAREA 4: Agregar Validación en Backend (1.5 horas)

**Archivo:** `app/routes/admin_routes.py`

**1. Validación de Email (línea ~1237)**

```python
import re

EMAIL_PATTERN = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

def validar_email(email):
    """Valida formato de email."""
    if not email or not re.match(EMAIL_PATTERN, email.strip()):
        raise ValueError("Email inválido")
    return email.strip().lower()

# En api_create_administrador (línea ~1237)
email = validar_email(payload.get("email") or "")

# En api_create_usuario_credencial (línea ~1462)
email = validar_email(payload["email"])
```

**2. Validación de Horas en Punto (línea ~1731)**

```python
HORA_EN_PUNTO_PATTERN = r'^([01]?\d|2[0-3]):00$'

def validar_hora_en_punto(hora):
    """Valida que la hora esté en punto (ej: 8:00, 10:00)."""
    if not hora or not re.match(HORA_EN_PUNTO_PATTERN, hora.strip()):
        raise ValueError("La hora debe ser en punto (ej: 8:00, 10:00)")
    return hora.strip()

# En api_create_franja (línea ~1737)
hora_inicio = validar_hora_en_punto(data.get("hora_inicio", ""))
hora_fin = validar_hora_en_punto(data.get("hora_fin", ""))

# En api_update_franja (línea ~1769)
hora_inicio = validar_hora_en_punto(data.get("hora_inicio", ""))
hora_fin = validar_hora_en_punto(data.get("hora_fin", ""))
```

**3. Validación de Código de Rol (línea ~1080)**

```python
CODIGO_ROL_PATTERN = r'^[A-Za-z0-9_.-]{2,64}$'

def validar_codigo_rol(codigo):
    """Valida código de rol: alfanumérico, guiones, puntos, underscores."""
    if not codigo or not re.match(CODIGO_ROL_PATTERN, codigo.strip()):
        raise ValueError("Código de rol debe ser alfanumérico (2-64 caracteres)")
    return codigo.strip().upper()

# En api_create_role (línea ~1088)
payload["codigo"] = validar_codigo_rol(payload["codigo"])

# En api_update_role (línea ~1127)
payload["codigo"] = validar_codigo_rol(payload["codigo"])
```

---

### TAREA 5: Testear Todo (30 min)

**Checklist de validación:**

- [ ] Abrir `/admin/configuracion/usuarios` → Sin errores en consola
- [ ] Abrir `/admin/configuracion/roles` → Sin errores en consola
- [ ] Crear un lugar con nombre válido → Funciona
- [ ] Intentar crear una franja con hora `8:30` → Rechaza en frontend Y backend
- [ ] Intentar crear un admin con email inválido `@invalid` → Rechaza en backend
- [ ] Intentar crear un rol con código `ROLE 123` (con espacio) → Rechaza en backend
- [ ] Búsqueda de usuarios → Funciona igual que antes
- [ ] CRUD de administradores → Funciona igual que antes
- [ ] Cargar página 2 veces → La segunda carga desde caché (más rápido)
- [ ] F12 → Network → No hay requests duplicados

---

## 📊 RESULTADO ESPERADO

| Métrica | Antes | Después |
|---------|-------|---------|
| Líneas duplicadas | ~2,000 | 0 |
| Archivos JS de módulos | 5 × ~500 líneas | 5 × ~150 líneas |
| Validación solo en frontend | ✅ | ❌ |
| Validación en backend | ❌ | ✅ |
| Caching implementado | ❌ | ✅ |
| Mantenibilidad | 🔴 | 🟢 |

---

## 🎯 SIGUIENTE PASO

Después de completar esto:
1. Ejecutar limpieza general (Prompt 2)
2. Testing completo
3. Desplegar a producción

---

**Estado:** Listo para ejecutar  
**Autor:** Arquitecto Senior  
**Próximo:** Proceder con Prompt 2 (Limpieza General)
