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

  // ===== VALIDATION: CLIENT-SIDE =====

  validarEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  },

  validarHoraEnPunto(hora) {
    return /^([01]?\d|2[0-3]):00$/.test(hora);
  },

  validarCodigoRol(codigo) {
    return /^[A-Za-z0-9_.-]{2,64}$/.test(codigo);
  },

  // ===== CACHING =====

  cache: {
    data: {},
    timestamps: {},
    CACHE_TTL: 5 * 60 * 1000,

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
