(function() {
  const form = document.querySelector('form');
  const serverAlert = document.querySelector('.alert.alert-danger');
  if (!form) return;

  function showLoginError(errorCode, fallbackMessage) {
    if (typeof window.showAppError === 'function') {
      window.showAppError({
        errorCode,
        defaultMessage: fallbackMessage || 'No fue posible iniciar sesión.'
      });
      return;
    }
    alert(fallbackMessage || 'No fue posible iniciar sesión.');
  }

  form.addEventListener('submit', function(e) {
    const identifier = document.getElementById('identifier');
    const password = document.getElementById('password');

    if (!identifier || !identifier.value.trim()) {
      e.preventDefault();
      showLoginError('LOGIN_IDENTIFIER_REQUIRED', 'Debes ingresar usuario o correo.');
      identifier?.focus();
      return false;
    }

    if (!password || !password.value) {
      e.preventDefault();
      showLoginError('LOGIN_PASSWORD_REQUIRED', 'Debes ingresar contraseña.');
      password?.focus();
      return false;
    }

    return true;
  });

  // Traduce errores del backend (401/429) a mensajes guiados del catálogo.
  if (serverAlert) {
    const txt = (serverAlert.textContent || '').toLowerCase();
    if (txt.includes('credenciales incorrectas')) {
      showLoginError('LOGIN_CREDENTIALS_INVALID', 'Credenciales incorrectas.');
    } else if (txt.includes('demasiados intentos')) {
      showLoginError('LOGIN_LOCKED_TEMPORARILY', 'Demasiados intentos. Intenta de nuevo más tarde.');
    }
  }
})();
