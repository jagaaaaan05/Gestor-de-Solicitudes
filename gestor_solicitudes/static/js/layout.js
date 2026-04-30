        // Auto-hide alerts after 5 seconds
        document.addEventListener('DOMContentLoaded', function() {
            // Allows keeping specific alerts visible using data-auto-hide="false".
            const alerts = document.querySelectorAll('.alert:not([data-auto-hide="false"])');
            alerts.forEach(alert => {
                setTimeout(() => {
                    if (window.bootstrap && window.bootstrap.Alert) {
                        const bsAlert = new bootstrap.Alert(alert);
                        bsAlert.close();
                    } else {
                        alert.remove();
                    }
                }, 5000);
            });

            // Inserta CSRF en formularios POST/PUT/PATCH/DELETE.
            const token = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
            document.querySelectorAll('form').forEach(form => {
                const method = (form.getAttribute('method') || 'GET').toUpperCase();
                if (!['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) return;
                if (form.querySelector('input[name="csrf_token"]')) return;
                const input = document.createElement('input');
                input.type = 'hidden';
                input.name = 'csrf_token';
                input.value = token || '';
                form.appendChild(input);
            });
        });

        // Fuerza cabecera CSRF en fetch same-origin para metodos mutables
        // y refresca token cuando el servidor lo rota.
        (function() {
            const originalFetch = window.fetch;
            window.fetch = async function(resource, init = {}) {
                const method = (init.method || 'GET').toUpperCase();
                let finalInit = init;

                if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
                    const token = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
                    const headers = new Headers(init.headers || {});
                    if (token && !headers.has('X-CSRF-Token')) {
                        headers.set('X-CSRF-Token', token);
                    }
                    finalInit = { ...init, headers };
                }

                const response = await originalFetch(resource, finalInit);

                const rotatedToken = response.headers.get('X-CSRF-Token');
                if (rotatedToken) {
                    const meta = document.querySelector('meta[name="csrf-token"]');
                    if (meta) meta.setAttribute('content', rotatedToken);
                    document.querySelectorAll('input[name="csrf_token"]').forEach(input => {
                        input.value = rotatedToken;
                    });
                }

                return response;
            };
        })();

        // Visor global de errores para mostrar fallos de acciones de forma consistente.
        window.showAppError = function(options = {}) {
            const resolved = (typeof window.resolveAppError === 'function')
                ? window.resolveAppError(options)
                : {
                    title: options.title || 'Error de operación',
                    message: options.message || 'Ocurrió un error al ejecutar la acción.',
                    details: options.details || ''
                };

            const title = resolved.title;
            const message = resolved.message;
            const details = resolved.details;
            const nextSteps = Array.isArray(resolved.nextSteps) ? resolved.nextSteps : [];

            const modalEl = document.getElementById('appErrorModal');
            const titleEl = document.getElementById('appErrorModalTitle');
            const messageEl = document.getElementById('appErrorModalMessage');
            const guidanceEl = document.getElementById('appErrorModalGuidance');
            const stepsEl = document.getElementById('appErrorModalSteps');
            const detailsEl = document.getElementById('appErrorModalDetails');

            if (!modalEl || !window.bootstrap || !window.bootstrap.Modal) {
                alert(`${title}: ${message}`);
                return;
            }

            if (titleEl) titleEl.innerHTML = `<i class="bi bi-exclamation-octagon me-2"></i>${title}`;
            if (messageEl) messageEl.textContent = message;

            if (guidanceEl && stepsEl) {
                if (nextSteps.length) {
                    stepsEl.innerHTML = nextSteps.map((step) => `<li>${String(step)}</li>`).join('');
                    guidanceEl.classList.remove('d-none');
                } else {
                    stepsEl.innerHTML = '';
                    guidanceEl.classList.add('d-none');
                }
            }

            if (detailsEl) {
                if (Array.isArray(details) && details.length) {
                    detailsEl.innerHTML = details.map((d) => `<div>- ${String(d)}</div>`).join('');
                } else if (typeof details === 'string' && details.trim()) {
                    detailsEl.textContent = details;
                } else {
                    detailsEl.textContent = '';
                }
            }

            const modal = window.bootstrap.Modal.getOrCreateInstance(modalEl);
            modal.show();
        };

        window.showApiError = function(payload = {}, fallback = {}) {
            window.showAppError({
                title: fallback.title,
                defaultMessage: fallback.message,
                message: payload.message,
                details: payload.details,
                errorCode: payload.error_code || payload.errorCode,
                requestId: payload.request_id || payload.requestId,
            });
        };
    
