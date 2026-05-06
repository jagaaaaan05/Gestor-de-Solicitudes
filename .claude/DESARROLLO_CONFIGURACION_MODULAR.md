# ESPECIFICACIÓN TÉCNICA: Refactorización Modular de Configuración

**Fecha**: 2026-05-06  
**Arquitecto**: Aprendiz Operaciones  
**Desarrollador**: Copilot (Full-Stack Senior)  
**Estado**: En Planificación  
**Criticidad**: Media (Mejora UX/Usabilidad)

---

## 📋 RESUMEN EJECUTIVO

### Problema Actual
El módulo de **Configuración** agrupa todas sus funcionalidades (Usuarios, Roles, Permisos, Ajustes, Catálogos) en una **ÚNICA página monolítica**. Aunque las rutas en el backend apunten a URLs diferentes (`/admin/configuracion/usuarios`, `/admin/configuracion/roles`, etc.), **todas cargan exactamente el mismo HTML** que renderiza todas las secciones simultáneamente, generando:

- ❌ Confusión del usuario por sobrecarga visual
- ❌ Performance degradada (DOM masivo, JavaScript innecesario)
- ❌ Imposibilidad de mantener estado isolado por sección
- ❌ Dificultad en testing (secciones interdependientes)

### Solución Propuesta
Crear **templates independientes por sección** de configuración. Cada ruta renderea SOLO su contenido relevante, mejorando claridad, rendimiento y mantenibilidad.

---

## 🏗️ ANÁLISIS ARQUITECTÓNICO

### Estado Actual (As-Is)
```
Routes (admin_routes.py)                  Templates (templates/)
├─ /admin/configuracion                  └─ admin_configuracion.html
├─ /admin/configuracion/usuarios              ├─ [Usuarios]
├─ /admin/configuracion/roles                 ├─ [Roles]
├─ /admin/configuracion/permisos              ├─ [Permisos/Matriz]
├─ /admin/configuracion/ajustes               ├─ [Ventana Solicitudes]
├─ /admin/configuracion/catalogos/areas       ├─ [Lugares]
├─ /admin/configuracion/catalogos/lugares     ├─ [Franjas]
├─ /admin/configuracion/catalogos/franjas     └─ [TODO JUNTO]
└─ /admin/configuracion/catalogos/unidades
```

**Problema**: Todas las rutas renderean la MISMA plantilla con TODAS las secciones visibles.

### Estado Deseado (To-Be)
```
Routes (admin_routes.py)                  Templates (templates/)
├─ /admin/configuracion/usuarios         └─ admin_configuracion_usuarios.html
├─ /admin/configuracion/roles            └─ admin_configuracion_roles.html
├─ /admin/configuracion/permisos         └─ admin_configuracion_permisos.html
├─ /admin/configuracion/ajustes          └─ admin_configuracion_ajustes.html
├─ /admin/configuracion/catalogos/areas  └─ admin_configuracion_catalogos_areas.html
├─ /admin/configuracion/catalogos/lugares└─ admin_configuracion_catalogos_lugares.html
├─ /admin/configuracion/catalogos/franjas└─ admin_configuracion_catalogos_franjas.html
├─ /admin/configuracion/catalogos/unidades
└─ /admin/configuracion/catalogos/actividades
```

**Ventaja**: Cada ruta renderea SOLO su plantilla específica, reduciendo DOM, mejorando UX.

---

## 🔧 ESPECIFICACIÓN TÉCNICA DETALLADA

### 1. TEMPLATES A CREAR

#### A. `admin_configuracion_usuarios.html`
**Contenido:**
- Card: "Asignación de credenciales" (Líneas 19-64 de `admin_configuracion.html`)
- Subtabla: "Credenciales usuarios operativos"
- Modal para crear/editar administradores
- Modal para crear/editar credenciales usuario

**JavaScript a usar:** `admin_configuracion.js` (funciones relacionadas: `cargarAdministradores()`, `cargarUsuariosCred()`, modales)

**Estado (Data Binding):**
- `administradores[]`
- `usuariosCredenciales[]`
- CSRF token

---

#### B. `admin_configuracion_roles.html`
**Contenido:**
- Card: "Matriz de Roles y Permisos" (Líneas 96-136)
- Matriz RBAC completa
- Filtros por rol y acción
- Botón "Nuevo rol"

**JavaScript a usar:** `admin_configuracion.js` (funciones: `cargarMatrizPermisos()`, `cargarRoles()`, modales de rol)

**Estado:**
- `roles[]`
- `permisos[]`
- `currentMatrixVisiblePermIds[]`

---

#### C. `admin_configuracion_permisos.html`
**Contenido:**
- Visualización tabular de la matriz de permisos (similar a roles pero solo lectura)
- Referencia educativa de permisos disponibles

**JavaScript a usar:** `admin_configuracion.js` (cargarPermisos)

**Estado:**
- `permisos[]`

---

#### D. `admin_configuracion_ajustes.html`
**Contenido:**
- Card: "Ventana de Solicitudes" (Líneas 140-190)
- Selector de día inicio/fin, hora apertura/cierre
- Checkbox de habilitación
- Fecha de cierre (opcional)
- Resumen de ventana actual

**JavaScript a usar:** `admin_configuracion.js` (funciones: `cargarSolicitudVentana()`, `guardarVentanaSolicitud()`)

**Estado:**
- `solicitudVentana`
- `diasSemana[]`

---

#### E. `admin_configuracion_catalogos_areas.html`
**Contenido:**
- Card: "Áreas" (análogo a lugares/franjas)
- Tabla CRUD de áreas
- Modal crear/editar
- Filtro

**JavaScript a usar:** Nuevo archivo `admin_configuracion_catalogos.js` con funciones generalizadas

**Estado:**
- `areas[]`

---

#### F. `admin_configuracion_catalogos_lugares.html`
**Contenido:**
- Card: "Lugares" (Líneas 195-210)
- CRUD completo
- Modal para nuevo lugar

**JavaScript a usar:** `admin_configuracion.js` o `admin_configuracion_catalogos.js`

**Estado:**
- `lugares[]`

---

#### G. `admin_configuracion_catalogos_franjas.html`
**Contenido:**
- Card: "Franjas Horarias" (Líneas 213-233)
- CRUD con validación de horas (solo en punto, ej: 8:00, 10:00)
- Modal con campos de hora

**JavaScript a usar:** `admin_configuracion.js` o `admin_configuracion_catalogos.js`

**Estado:**
- `franjas[]`

---

#### H. `admin_configuracion_catalogos_unidades.html`
**Contenido:**
- Gestión de unidades funcionales
- CRUD: crear, editar, eliminar
- Asignación de cupos generales
- Restricciones por usuario (integración con `/api/usuarios-restricciones`)

---

#### I. `admin_configuracion_catalogos_actividades.html`
**Contenido:**
- Gestión de actividades
- CRUD completo

---

### 2. RUTAS A ACTUALIZAR (admin_routes.py)

Líneas actuales con problema:
```python
@admin_bp.route("/configuracion/usuarios", methods=["GET"])
@require_permission("config.view")
def configuracion_usuarios():
    return render_template("admin_configuracion.html")  # ❌ MONOLÍTICO
```

**Cambio necesario:**
```python
@admin_bp.route("/configuracion/usuarios", methods=["GET"])
@require_permission("config.view")
def configuracion_usuarios():
    return render_template("admin_configuracion_usuarios.html")  # ✅ ESPECÍFICO
```

**Rutas a cambiar:**
- `configuracion_usuarios()` → `admin_configuracion_usuarios.html`
- `configuracion_roles()` → `admin_configuracion_roles.html`
- `configuracion_permisos()` → `admin_configuracion_permisos.html`
- `configuracion_ajustes()` → `admin_configuracion_ajustes.html`
- `configuracion_catalogos_areas()` → `admin_configuracion_catalogos_areas.html`
- `configuracion_catalogos_lugares()` → `admin_configuracion_catalogos_lugares.html`
- `configuracion_catalogos_franjas()` → `admin_configuracion_catalogos_franjas.html`
- `configuracion_catalogos_unidades()` → `admin_configuracion_catalogos_unidades.html`
- `configuracion_catalogos_actividades()` → `admin_configuracion_catalogos_actividades.html`

**Líneas afectadas:** 843-902

---

### 3. JAVASCRIPT A REFACTORIZAR

**Archivo actual:** `static/js/admin_configuracion.js`

**Estrategia:**
1. Mantener funciones CORE (escapeHtml, getCsrfToken, showUiError, etc.)
2. **Dividir en módulos lógicos:**
   - `admin_configuracion_usuarios.js` – solo usuario/admin logic
   - `admin_configuracion_roles.js` – solo roles/permisos logic
   - `admin_configuracion_ajustes.js` – solo ventana solicitudes
   - `admin_configuracion_catalogos.js` – lógica genérica CRUD para catálogos (lugares, franjas, áreas, unidades, actividades)

3. Cada template incluirá SOLO su JS correspondiente:
   ```html
   {% block extra_js %}
   <script src="{{ url_for('static', filename='js/admin_configuracion_usuarios.js') }}"></script>
   {% endblock %}
   ```

4. **Mantener funcionalidad idéntica:** No cambiar lógica de negocio, solo separar por contexto.

---

### 4. VALIDACIÓN Y TESTING

#### ✅ Validaciones Funcionales
- [ ] Cada sección carga sin dependencias de otras secciones
- [ ] El menú "Configuración" en navbar redirige correctamente a cada subsección
- [ ] Los botones de acción (Nuevo usuario, Nuevo rol, etc.) abren modales correctos
- [ ] CRUD completo funciona en cada sección (Create, Read, Update, Delete)
- [ ] Mensajes de error/éxito se muestran correctamente
- [ ] Validaciones de formulario funcionan

#### ✅ Validaciones de UI/UX
- [ ] El título de página refleja la sección actual
- [ ] El breadcrumb/navegación indica dónde estás
- [ ] No hay elementos de otras secciones visibles
- [ ] Performance: tiempos de carga < 2s por sección
- [ ] Responsive design funciona en mobile/tablet

#### ✅ Validaciones de Seguridad
- [ ] Permisos `config.view`, `config.edit`, `config.create`, `config.delete` se respetan
- [ ] CSRF protection funciona en cada endpoint
- [ ] XSS prevention via `escapeHtml()` en todos los renderizados
- [ ] No hay exposición de datos sensibles en HTML

#### ✅ Validaciones de Integración
- [ ] Cambios en una sección no afectan otras (ej: crear rol no rompe usuarios)
- [ ] Las restricciones de usuario (`/api/usuarios-restricciones`) funcionan en la sección de usuarios
- [ ] La matriz de cupos sigue funcionando independientemente

---

## 🎯 PLAN DE IMPLEMENTACIÓN

### FASE 1: Preparación (30 min)
1. Crear estructura de templates base
2. Crear estructura de archivos JS separados
3. Validar que todas las APIs siguen siendo accesibles

### FASE 2: Implementación por Sección (2-3 horas)
**Orden recomendado (por complejidad):**
1. **Ajustes** (más simple, solo form)
2. **Lugares + Franjas** (CRUD similar, reutilizable)
3. **Áreas + Unidades + Actividades** (CRUD genérico)
4. **Usuarios** (complejo: admins + usuarios cred + restricciones)
5. **Roles** (complejo: matriz de permisos)

### FASE 3: Validación (1 hora)
1. Testing funcional de cada sección
2. Testing de navegación y menú
3. Testing de permisos y seguridad
4. Testing de performance

### FASE 4: Limpieza (30 min)
1. Eliminar referencias al template monolítico (`admin_configuracion.html`)
2. Documentar en CLAUDE.md los cambios
3. Validar que no hay broken links

---

## 📊 IMPACTO ESPERADO

### Mejoras de UX
- ✅ Interfaz menos abrumadora (menos elementos en pantalla)
- ✅ Usuarios encuentran funcionalidad más rápidamente
- ✅ Reducción de clicks necesarios

### Mejoras Técnicas
- ✅ DOM ~60-70% más pequeño por sección
- ✅ JavaScript más modular y mantenible
- ✅ Menor consumo de memoria en navegador
- ✅ Tiempo de renderización más rápido

### Mantenibilidad
- ✅ Cambios futuros aislados por sección
- ✅ Testing más granular
- ✅ Onboarding de nuevos devs más fácil

---

## 🔄 EVALUACIÓN DE OTRAS SECCIONES

### ✅ YA SEPARADAS (No requieren cambios)
1. **Panel de Administración** → `admin_panel.html` (única)
2. **Gestionar Solicitudes** → `admin_solicitudes.html` (única)
3. **Estadísticas** → `admin_estadisticas.html` (única)
4. **Matriz de Cupos** → `admin_matriz_cupos.html` (única)
5. **Auditoría** → `admin_auditoria.html` (única)

### ⚠️ SECUNDARIOS (Futuro)
1. **Matriz de Permisos** – Actualmente integrada en "Roles", podría separarse
2. **Restricciones de Usuario** – Actualmente integrada en "Usuarios", podría tener vista dedicada

---

## 📝 NOTAS IMPORTANTES

### Preservar
- [ ] Toda lógica de negocio (APIs, validaciones, auditoría)
- [ ] Estilos CSS existentes (`admin_configuracion.css`)
- [ ] Comentarios FIX/CHANGE en el código
- [ ] Funciones de error handling y CSRF

### Reusables
- [ ] `escapeHtml()` – función de prevención XSS (incluir en cada JS)
- [ ] `getCsrfToken()` – obtener token CSRF
- [ ] `showUiError()` y `showUiSuccess()` – notificaciones
- [ ] Modales Bootstrap (aprovechar reutilización)

### Testing Manual Recomendado
```bash
# 1. Crear nuevo usuario desde sección de Usuarios
# 2. Asignar rol desde sección de Roles
# 3. Crear lugar desde sección de Catálogos → Lugares
# 4. Cambiar ventana de solicitudes desde Ajustes
# 5. Verificar que permisos se respetan (login como admin sin perms)
# 6. Verificar que breadcrumb/menú activo refleja ubicación actual
```

---

## 📎 ARCHIVOS A MODIFICAR

| Archivo | Cambio | Líneas |
|---------|--------|--------|
| `app/routes/admin_routes.py` | Actualizar renders | 843-902 |
| `templates/admin_configuracion.html` | ELIMINAR o archivar | - |
| `templates/admin_configuracion_usuarios.html` | CREAR | - |
| `templates/admin_configuracion_roles.html` | CREAR | - |
| `templates/admin_configuracion_permisos.html` | CREAR | - |
| `templates/admin_configuracion_ajustes.html` | CREAR | - |
| `templates/admin_configuracion_catalogos_areas.html` | CREAR | - |
| `templates/admin_configuracion_catalogos_lugares.html` | CREAR | - |
| `templates/admin_configuracion_catalogos_franjas.html` | CREAR | - |
| `templates/admin_configuracion_catalogos_unidades.html` | CREAR | - |
| `templates/admin_configuracion_catalogos_actividades.html` | CREAR | - |
| `static/js/admin_configuracion.js` | Dividir/Refactor | - |
| `static/js/admin_configuracion_usuarios.js` | CREAR | - |
| `static/js/admin_configuracion_roles.js` | CREAR | - |
| `static/js/admin_configuracion_ajustes.js` | CREAR | - |
| `static/js/admin_configuracion_catalogos.js` | CREAR | - |
| `static/css/admin_configuracion.css` | MANTENER | - |

---

## 🚀 SUCCESS CRITERIA

✅ **La iniciativa se considera exitosa cuando:**
1. Todas las 9 nuevas rutas cargan su template específico (no monolítico)
2. El menú "Configuración" en navbar funciona correctamente
3. Performance: páginas cargan en < 2 segundos
4. CRUD completo funciona en cada sección
5. No hay regresiones en otras secciones del admin
6. Tests de seguridad pasan (CSRF, XSS, permisos)
7. Documentación actualizada en CLAUDE.md

---

**Preparado por:** Arquitecto Senior  
**Revisado por:** (Pendiente)  
**Aprobado por:** (Pendiente)
