    // Validacion de formulario
    const form = document.querySelector('form');
    if (!form) {
        console.warn('Formulario de login no encontrado.');
        return;
    }

    form.addEventListener('submit', function(e) {
        if (!document.getElementById('username').value.trim()) {
            e.preventDefault();
            alert('Por favor ingrese el usuario');
            return false;
        }
        if (!document.getElementById('password').value) {
            e.preventDefault();
            alert('Por favor ingrese la contraseña');
            return false;
        }
    });
