# 🎯 PROMPT TÉCNICO PARA DESARROLLADOR COPILOT

**De:** Arquitecto Senior  
**Para:** Copilot (Full-Stack Developer)  
**Proyecto:** Gestor de Solicitudes - Refactorización de Configuración  
**Complejidad:** Media | **Tiempo Estimado:** 3-4 horas  
**Prioridad:** Alta (Mejora UX)

---

## 📌 CONTEXTO PARA EL DESARROLLADOR

### ¿Qué sucede AHORA? (Problema)
Cuando un usuario hace clic en el menú "Configuración" > "Usuarios", la aplicación lo envía a `/admin/configuracion/usuarios`, pero **la página que carga contiene TODO**: Usuarios, Roles, Permisos, Ajustes, Lugares, Franjas. Todo en una única página monolítica.

**Esto es un problema porque:**
1. Los usuarios se pierden (demasiada información)
2. El navegador carga un DOM innecesariamente grande (~1500 líneas HTML)
3. El JavaScript intenta inicializar funciones que no existen en esa sección
4. Cada sección interfiere con las otras

### ¿Qué debería pasar? (Solución)
Cuando el usuario haga clic en **"Usuarios"**, debería ver SOLO la sección de Usuarios. Cuando haga clic en **"Roles"**, SOLO Roles. Cada sección en su propia página limpia y independiente.

---

## 🛠️ TU TAREA ESPECÍFICA

### PASO 1: Entender la Estructura Actual (5 minutos)
```
📂 app/routes/admin_routes.py
   └─ Líneas 843-902: Rutas de configuración (9 rutas)
      - configuracion_usuarios() ← renderiza admin_configuracion.html
      - configuracion_roles() ← renderiza admin_configuracion.html
      - configuracion_permisos() ← renderiza admin_configuracion.html
      - etc...

📂 templates/admin_configuracion.html
   └─ 390 líneas: TODAS las secciones mezcladas
      ├─ Líneas 19-64: Usuarios y Credenciales
      ├─ Líneas 67-94: Restricciones por unidad
      ├─ Líneas 97-137: Matriz Roles/Permisos
      ├─ Líneas 140-190: Ventana de Solicitudes
      ├─ Líneas 193-234: Catálogos (Lugares, Franjas)
      └─ Líneas 236-383: Modales (iguales para todos)

📂 static/js/admin_configuracion.js
   └─ ~2000 líneas: Todo mezclado
      ├─ cargarAdministradores()
      ├─ cargarRoles()
      ├─ cargarSolicitudVentana()
      └─ etc...
```

**Tu objetivo:**  
Separa todo esto en 9 archivos independientes, uno por sección.

---

### PASO 2: Crear las 9 Nuevas Plantillas HTML

Crea estos archivos en `templates/`:

#### 2.1 `admin_configuracion_usuarios.html`
**Qué incluir:**
- Encabezado con título "Asignación de credenciales"
- Botón "Volver al panel" (al panel admin)
- Card principal para admins (tabla + filtro)
- Card para usuarios operativos (tabla + filtro)
- Modal `modalCredenciales` para crear/editar
- Modal `modalRestricciones` para asignar unidades
- Script que cargue solo `admin_configuracion_usuarios.js`

**De dónde copiar:**
- Encabezado: líneas 10-16 de `admin_configuracion.html`
- Contenido: líneas 19-94 (adminUsersSection + userRestrictionsSection)
- Modales: líneas 280-375 (modalCredenciales + modalRestricciones)
- CSS/JS: línea 6 + 386

**Cambios:**
```html
<!-- ANTES -->
<link rel="stylesheet" href="{{ url_for('static', filename='css/admin_configuracion.css') }}">
<script src="{{ url_for('static', filename='js/admin_configuracion.js') }}"></script>

<!-- DESPUÉS -->
<link rel="stylesheet" href="{{ url_for('static', filename='css/admin_configuracion.css') }}">
<script src="{{ url_for('static', filename='js/admin_configuracion_usuarios.js') }}"></script>
```

---

#### 2.2 `admin_configuracion_roles.html`
**Qué incluir:**
- Encabezado con título "Matriz de Roles y Permisos"
- Card principal (tabla + filtros)
- Modal `modalTexto` para crear/editar rol
- Script que cargue solo `admin_configuracion_roles.js`

**De dónde copiar:**
- Encabezado: líneas 10-16
- Contenido: líneas 97-137 (rolesSection)
- Modales: líneas 236-278 (modalTexto para Roles)
- CSS/JS: línea 6 + 386

---

#### 2.3 `admin_configuracion_permisos.html`
**Qué incluir:**
- Encabezado con título "Permisos Disponibles"
- Vista de referencia de permisos (tabla simple, lectura)
- Script que cargue solo `admin_configuracion_permisos.js`

**De dónde copiar:**
- Es principalmente una vista read-only basada en `/api/permisos`

---

#### 2.4 `admin_configuracion_ajustes.html`
**Qué incluir:**
- Encabezado con título "Ajustes - Ventana de Solicitudes"
- Card principal (formulario + botón guardar)
- Script que cargue solo `admin_configuracion_ajustes.js`

**De dónde copiar:**
- Encabezado: líneas 10-16
- Contenido: líneas 140-190 (ajustesSection)
- CSS/JS: línea 6 + 386

---

#### 2.5 `admin_configuracion_catalogos_areas.html`
**Qué incluir:**
- Encabezado con título "Catálogos - Áreas"
- Card principal (tabla + botón nuevo)
- Modal `modalTexto` para crear/editar
- Script que cargue solo `admin_configuracion_catalogos.js`

**De dónde copiar:**
- Estructura similar a lugares/franjas
- No existe en el archivo actual, pero sigue patrón similar

---

#### 2.6 `admin_configuracion_catalogos_lugares.html`
**Qué incluir:**
- Encabezado con título "Catálogos - Lugares"
- Card principal (tabla + botón nuevo)
- Modal `modalTexto` para crear/editar
- Script que cargue solo `admin_configuracion_catalogos.js`

**De dónde copiar:**
- Encabezado: líneas 10-16
- Contenido: líneas 195-210 (lugaresSection)
- Modales: líneas 236-278 (modalTexto)
- CSS/JS: línea 6

---

#### 2.7 `admin_configuracion_catalogos_franjas.html`
**Qué incluir:**
- Encabezado con título "Catálogos - Franjas Horarias"
- Card principal (tabla + botón nuevo)
- Modal `modalTexto` con campos de hora (validación en punto)
- Script que cargue solo `admin_configuracion_catalogos.js`

**De dónde copiar:**
- Encabezado: líneas 10-16
- Contenido: líneas 213-233 (franjasSection)
- Modales: líneas 236-278 (modalTexto, pero con franjaFields visible)
- CSS/JS: línea 6

---

#### 2.8 `admin_configuracion_catalogos_unidades.html`
**Qué incluir:**
- Encabezado con título "Catálogos - Unidades Funcionales"
- Card principal (tabla + botón nuevo)
- Modal para crear/editar con campo "Cupos generales"
- Script que cargue solo `admin_configuracion_catalogos.js`

**De dónde copiar:**
- Similar a lugares/franjas
- Integra datos de `/api/unidades`

---

#### 2.9 `admin_configuracion_catalogos_actividades.html`
**Qué incluir:**
- Encabezado con título "Catálogos - Actividades"
- Card principal (tabla + botón nuevo)
- Modal `modalTexto` para crear/editar
- Script que cargue solo `admin_configuracion_catalogos.js`

**De dónde copiar:**
- Misma estructura que Áreas
- Integra datos de `/api/actividades`

---

### PASO 3: Actualizar las Rutas (admin_routes.py)

Líneas 843-902 actualmente dicen:
```python
@admin_bp.route("/configuracion/usuarios", methods=["GET"])
@require_permission("config.view")
def configuracion_usuarios():
    return render_template("admin_configuracion.html")  # ❌ MONOLÍTICO
```

**Cambiar a:**
```python
@admin_bp.route("/configuracion/usuarios", methods=["GET"])
@require_permission("config.view")
def configuracion_usuarios():
    return render_template("admin_configuracion_usuarios.html")  # ✅ ESPECÍFICO
```

**Para cada ruta:**
- `configuracion_usuarios()` → `admin_configuracion_usuarios.html`
- `configuracion_roles()` → `admin_configuracion_roles.html`
- `configuracion_permisos()` → `admin_configuracion_permisos.html`
- `configuracion_ajustes()` → `admin_configuracion_ajustes.html`
- `configuracion_catalogos_areas()` → `admin_configuracion_catalogos_areas.html`
- `configuracion_catalogos_lugares()` → `admin_configuracion_catalogos_lugares.html`
- `configuracion_catalogos_franjas()` → `admin_configuracion_catalogos_franjas.html`
- `configuracion_catalogos_unidades()` → `admin_configuracion_catalogos_unidades.html`
- `configuracion_catalogos_actividades()` → `admin_configuracion_catalogos_actividades.html`

**Nota:** No cambies la ruta legacy `/configuracion` (línea 835) por ahora, puede redirigir a usuarios.

---

### PASO 4: Dividir el JavaScript

Crea estos archivos en `static/js/`:

#### 4.1 `admin_configuracion_usuarios.js`
**Mantener funciones:**
- Todas las funciones que contengan "Admin" o "UsuariosCred"
- `escapeHtml()`, `getCsrfToken()`, `showUiError()`, `showUiSuccess()`
- Modal setup para `modalCredenciales` y `modalRestricciones`
- Búsqueda/filtro para admins y usuarios
- CRUD: create, update, delete admins/usuarios

**APIs que usará:**
- `GET /api/administradores`
- `POST /api/administradores`
- `PUT /api/administradores/<id>`
- `DELETE /api/administradores/<id>`
- `GET /api/usuarios-credenciales`
- `POST /api/usuarios-credenciales`
- `PUT /api/usuarios-credenciales/<id>`
- `DELETE /api/usuarios-credenciales/<id>`
- `GET /api/usuarios-restricciones`
- `POST /api/usuarios-restricciones/<id>`
- `GET /api/roles` (para dropdown)

---

#### 4.2 `admin_configuracion_roles.js`
**Mantener funciones:**
- `cargarMatrizPermisos()`, `cargarRoles()`, `cargarPermisos()`
- Modal setup para `modalTexto` con campos de rol
- Búsqueda/filtro de roles
- CRUD: create, update, delete roles
- Lógica de matriz de permisos

**APIs que usará:**
- `GET /api/roles`
- `POST /api/roles`
- `PUT /api/roles/<id>`
- `DELETE /api/roles/<id>`
- `GET /api/permisos`

---

#### 4.3 `admin_configuracion_permisos.js`
**Mantener funciones:**
- `cargarPermisos()`
- Renderizado tabular

**APIs que usará:**
- `GET /api/permisos`

---

#### 4.4 `admin_configuracion_ajustes.js`
**Mantener funciones:**
- `cargarSolicitudVentana()`
- `guardarVentanaSolicitud()`
- Validaciones de horario
- Manejo de fecha de cierre (limpiar/establecer)

**APIs que usará:**
- `GET /api/solicitud-ventana`
- `PUT /api/solicitud-ventana`

---

#### 4.5 `admin_configuracion_catalogos.js`
**Mantener funciones:**
- Funciones genéricas CRUD reutilizables para: Áreas, Lugares, Franjas, Unidades, Actividades
- `escapeHtml()`, `getCsrfToken()`, etc.
- Modal setup genérico
- Búsqueda/filtro genérico
- Validaciones (ej: horas en punto para franjas)

**APIs que usará:**
- `GET/POST/PUT/DELETE /api/areas`
- `GET/POST/PUT/DELETE /api/lugares`
- `GET/POST/PUT/DELETE /api/franjas`
- `GET/POST/PUT/DELETE /api/unidades`
- `GET/POST/PUT/DELETE /api/actividades`

**Patrón a seguir:**
```javascript
// Genérico para cualquier catálogo
function cargarCatalogo(tipo, endpoint) {
  fetch(`/api/${endpoint}`)
    .then(r => r.json())
    .then(data => {
      if (data.status === 'success') {
        renderizarTabla(tipo, data.data);
      }
    });
}

function crearItem(tipo, endpoint, payload) {
  fetch(`/api/${endpoint}`, {
    method: 'POST',
    headers: { 'X-CSRF-Token': getCsrfToken() },
    body: JSON.stringify(payload)
  }).then(...);
}
```

---

### PASO 5: Validación

#### Checklist Funcional
- [ ] Abrir `/admin/configuracion/usuarios` → ve SOLO usuarios (sin roles, sin permisos, etc)
- [ ] Abrir `/admin/configuracion/roles` → ve SOLO roles
- [ ] Abrir `/admin/configuracion/ajustes` → ve SOLO ventana de solicitudes
- [ ] Abrir `/admin/configuracion/catalogos/lugares` → ve SOLO lugares
- [ ] Crear usuario → funciona
- [ ] Editar usuario → funciona
- [ ] Eliminar usuario → funciona
- [ ] Crear rol → funciona
- [ ] Asignar permisos a rol → funciona
- [ ] Cambiar ventana de solicitudes → funciona
- [ ] Menú dropdown "Configuración" abre/cierra correctamente
- [ ] Cada item del menú lleva a su sección

#### Checklist de Performance
- [ ] Página de usuarios carga en < 2 segundos
- [ ] Página de roles carga en < 2 segundos
- [ ] No hay errores en consola (F12 → Console)
- [ ] No hay memory leaks (F12 → Performance → Memory)

#### Checklist de Seguridad
- [ ] CSRF token se envía en cada POST/PUT/DELETE
- [ ] XSS: escribir `<script>alert('XSS')</script>` en un campo → se renderiza como texto, no como script
- [ ] Permisos: usuario sin `config.view` no puede acceder a /admin/configuracion/*
- [ ] Auditoría: cambios quedan registrados en `audit_log`

---

## 📋 GUÍA PASO A PASO (ORDEN RECOMENDADO)

### Orden de Implementación (por complejidad creciente)

**1. Ajustes (15 min)** → Más simple, solo formulario
```
- Crear admin_configuracion_ajustes.html
- Crear admin_configuracion_ajustes.js
- Actualizar ruta en admin_routes.py
- Testear: cambiar ventana de solicitudes
```

**2. Catálogos Simple (45 min)** → Lugares, Áreas, Unidades, Actividades (reutilizables)
```
- Crear admin_configuracion_catalogos_lugares.html
- Crear admin_configuracion_catalogos_areas.html
- Crear admin_configuracion_catalogos_unidades.html
- Crear admin_configuracion_catalogos_actividades.html
- Crear admin_configuracion_catalogos.js (compartido)
- Actualizar rutas (4 rutas)
- Testear: CRUD de lugares
```

**3. Franjas (20 min)** → Similar pero con validación de horas
```
- Crear admin_configuracion_catalogos_franjas.html
- Actualizar admin_configuracion_catalogos.js
- Actualizar ruta
- Testear: validación de horas en punto (8:00, 10:00, etc)
```

**4. Roles (45 min)** → Complejo: matriz de permisos
```
- Crear admin_configuracion_roles.html
- Crear admin_configuracion_roles.js
- Actualizar ruta
- Testear: crear rol, asignar permisos, matriz renderiza correctamente
```

**5. Usuarios (60 min)** → Más complejo: 2 tablas + 2 modales + restricciones
```
- Crear admin_configuracion_usuarios.html
- Crear admin_configuracion_usuarios.js
- Actualizar ruta
- Testear: CRUD admins, CRUD usuarios cred, asignar restricciones
```

**6. Permisos (10 min)** → Solo lectura
```
- Crear admin_configuracion_permisos.html
- Crear admin_configuracion_permisos.js
- Actualizar ruta
- Testear: cargar y mostrar permisos disponibles
```

**TOTAL: 3-4 horas de trabajo**

---

## 🔍 DETALLES TÉCNICOS IMPORTANTES

### Modales Compartidos
Algunos modales se usan en múltiples secciones:
- `modalTexto` → Usado en Roles, Lugares, Franjas, Áreas, Unidades, Actividades
- `modalCredenciales` → Usado solo en Usuarios
- `modalRestricciones` → Usado solo en Usuarios

**Estrategia:** Incluye el modal en la plantilla donde se use. Los JS no intenta reutilizar modales entre páginas (simplifica mantenimiento).

### Validaciones Especiales
- **Franjas:** Horas deben ser en punto (8:00, no 8:30)
  ```javascript
  // Validación en JavaScript
  if (hora.endsWith(':00')) { // Válido
    // Guardar
  } else {
    showUiError('Validación', 'Las horas deben ser en punto (ej: 8:00, 10:00)');
  }
  ```

- **Usuarios:** Email debe ser único
- **Roles:** Código debe ser único y alfanumérico

### Datos Iniciales
Cuando la página carga, llama a su API correspondiente:
```javascript
// admin_configuracion_usuarios.js - al cargar
document.addEventListener('DOMContentLoaded', () => {
  cargarAdministradores();
  cargarUsuariosCred();
  cargarRoles(); // Para dropdown
});
```

### Manejo de Errores
Toda promesa fallida debe llamar a `showUiError()`:
```javascript
fetch('/api/usuarios-credenciales')
  .then(r => r.json())
  .then(data => {
    if (data.status === 'success') {
      // Renderizar
    } else {
      showUiError('Error', data.message || 'Error desconocido');
    }
  })
  .catch(err => {
    showUiError('Error de conexión', err.message);
  });
```

---

## 🎓 REFERENCIAS DEL PROYECTO

### Archivos Base (no modificar)
- `app/routes/admin_routes.py` – Líneas 1-1800 (APIs y helpers)
- `static/css/admin_configuracion.css` – Estilos compartidos (reutilizar)
- `templates/layout.html` – Base HTML
- `KERNEL/security.py` – `require_permission()`, `hash_password()`, etc.

### Patrones a Seguir
- **Búsqueda:** Mismo patrón que líneas 30-31 de `admin_configuracion.html` (input + fetch)
- **Modales:** Bootstrap Modal (ya incluido en layout.html)
- **Errores:** `showUiError()` o toast
- **Auditoría:** Backend lo hace automáticamente

---

## ❓ PREGUNTAS FRECUENTES PARA EL DESARROLLADOR

**P: ¿Debo crear nuevas APIs?**  
A: No. Todas las APIs ya existen. Solo separa HTML/JS.

**P: ¿Los estilos CSS van a funcionar?**  
A: Sí. Mantén `<link rel="stylesheet" href="{{ url_for('static', filename='css/admin_configuracion.css') }}">`

**P: ¿Qué hago con el `admin_configuracion.html` original?**  
A: Después de validar que todo funciona, archívalo o elimínalo. Por ahora, déjalo.

**P: ¿Las restricciones de usuario van dónde?**  
A: En `admin_configuracion_usuarios.html`. Es una sección dentro de usuarios.

**P: ¿Qué pasa si voy a `/admin/configuracion`?**  
A: La ruta legacy (línea 835) puede redirigir a `/admin/configuracion/usuarios` o al panel. TBD.

---

## 📞 SUPPORT

Si encuentras un bloqueo:
1. Verifica que el endpoint API existe (testea con curl o postman)
2. Revisa la consola del navegador (F12 → Console)
3. Verifica permisos: `@require_permission("config.view")`
4. Revisa modales: ¿está el `id` correcto en el HTML?
5. Revisa CSRF: ¿incluiste `getCsrfToken()`?

---

**¡Ahora estás listo para comenzar!**  
**Comienza con Ajustes (la más simple) y avanza hacia Usuarios (la más compleja).**
