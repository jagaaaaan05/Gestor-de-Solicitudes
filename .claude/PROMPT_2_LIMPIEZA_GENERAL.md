# PROMPT 2: LIMPIEZA GENERAL Y DEPURACIÓN DEL PROYECTO

**Prioridad:** ALTA | **Duración estimada:** 2-3 horas  
**Objetivo:** Eliminar archivos innecesarios, código muerto y optimizar estructura

---

## 📋 CONTEXTO

El proyecto ha sido desarrollado con archivos de test, coverage, y código muerto que debería eliminarse. El objetivo es dejar el proyecto LIMPIO, ORDENADO y listo para producción.

---

## 🎯 TAREAS ESPECÍFICAS

### TAREA 1: Identificar y Eliminar Archivos de Test/Coverage (30 min)

**Archivos a ELIMINAR (no son parte de la app principal):**

```
c:\Users\EM00243\Desktop\gestor_solicitudes\
├─ coverage.json ❌ ELIMINAR
├─ coverage_out.txt ❌ ELIMINAR
├─ test_results.txt ❌ ELIMINAR
├─ smoke_auth_cookie.txt ❌ ELIMINAR
├─ RELEASE_BASELINE.txt ❌ EXAMINAR (si está vacío → eliminar)
├─ DEPENDENCIAS_EJECUCION.txt ❌ EXAMINAR
├─ tests/ ❌ ELIMINAR (directorio completo)
├─ static/js/admin_configuracion.test.js ❌ ELIMINAR
├─ static/js/admin_matriz_cupos.test.js ❌ ELIMINAR
└─ static/js/admin_configuracion.test.js ❌ ELIMINAR
```

**Comando para verificar:**
```bash
find c:/Users/EM00243/Desktop/gestor_solicitudes -type f \
  \( -name "*.test.js" -o -name "coverage*" -o -name "test_*" \) \
  -exec ls -lh {} \;
```

**Antes de eliminar:** Verificar que ninguno contiene lógica importante ejecutando `grep -r "export"` en ellos.

---

### TAREA 2: Limpiar Archivos Obsoletos del Template Antiguo (20 min)

**Archivo a ELIMINAR:**

```
c:\Users\EM00243\Desktop\gestor_solicitudes\templates\
└─ admin_configuracion.html ❌ ELIMINAR (reemplazado por 9 templates nuevos)
```

**Verificar antes:**
- Asegurate de que TODAS las 9 nuevas plantillas existen y funcionan
- Haz un commit de los cambios ANTES de eliminar este archivo

---

### TAREA 3: Limpiar JavaScript Antiguo (20 min)

**Archivo a ELIMINAR:**

```
c:\Users\EM00243\Desktop\gestor_solicitudes\static\js\
└─ admin_configuracion.js ❌ ELIMINAR (dividido en 5 módulos nuevos)
```

**Verificar antes:**
- Asegurate de que TODOS los módulos nuevos existen:
  - admin_configuracion_usuarios.js ✅
  - admin_configuracion_roles.js ✅
  - admin_configuracion_permisos.js ✅
  - admin_configuracion_ajustes.js ✅
  - admin_configuracion_catalogos.js ✅
  - admin_configuracion_base.js ✅ (NUEVO - centralizado)

---

### TAREA 4: Eliminar Código Muerto (1.5 horas)

**Búsqueda de código muerto:**

#### 4.1 Funciones no utilizadas

```bash
# Buscar funciones definidas pero nunca llamadas
grep -rn "^function\|^async function" static/js/*.js | grep -v "admin_configuracion_base"

# Ejemplo de lo que buscar:
# static/js/admin_configuracion_usuarios.js:50: function unusedFunction() { ... }
# (grep si existe "unusedFunction(" en el resto del archivo)
```

#### 4.2 Variables no utilizadas

```javascript
// En cada módulo, buscar:
let administradores = [];  // ← ¿Se usa "administradores" en el archivo?
let usuariosCredenciales = [];  // ← ¿Se usa "usuariosCredenciales"?

// Si existe "let x = []" pero nunca aparece "x." o "x =" → ELIMINAR
```

#### 4.3 Comentarios obsoletos

```javascript
// Buscar:
// ❌ [Task 1] - Comentarios sobre tareas completadas
// ❌ [Bug X] - Bugs ya arreglados
// ❌ FIX: [X] - Fixes ya implementados en el nuevo código

// MANTENER SOLO comentarios que expliquen LÓGICA NO OBVIA
```

**Archivos a revisar:**

```
static/js/admin_configuracion_usuarios.js
static/js/admin_configuracion_roles.js
static/js/admin_configuracion_permisos.js
static/js/admin_configuracion_ajustes.js
static/js/admin_configuracion_catalogos.js
app/routes/admin_routes.py (lineas 1-100, verificar imports no usados)
```

**Ejemplo de limpieza:**

```javascript
// ANTES
let administradores = [];
let usuariosCredenciales = [];
let usuariosRestricciones = [];
let roles = [];
let unidadesFuncionales = []; // ❌ Nunca se usa
let modalCredencialesEl = null;
let modalCredenciales = null; // ❌ Nunca se asigna después de inicializar
let solicitudPreviewHandlersBound = false; // ❌ Variable global innecesaria

// [Task 1] Esto fue para el modal de usuarios
// [Bug 2] Se arregló la navegación
// FIX: [auth] Ya no usamos esto

function cargarAdministradores() { ... }
function cargarRoles() { ... }
function unusedFunction() { ... } // ❌ NUNCA SE LLAMA - ELIMINAR

// DESPUÉS
let administradores = [];
let usuariosCredenciales = [];
let usuariosRestricciones = [];
let roles = [];

function cargarAdministradores() { ... }
function cargarRoles() { ... }
```

---

### TAREA 5: Limpiar CSS Innecesario (20 min)

**Verificar:** `static/css/admin_configuracion.css`

```bash
# Buscar clases CSS que NO se usan en los templates
grep -oh "class=\"[^\"]*\"" templates/admin_configuracion_*.html | \
  sed 's/class="//g' | sed 's/"//g' | tr ' ' '\n' | sort -u > /tmp/used_classes.txt

# Comparar con clases definidas en CSS
```

**Si hay clases no utilizadas:**
```css
/* ELIMINAR */
.unused-class {
  color: red;
}

.another-unused {
  display: flex;
}
```

**Mantener:**
```css
/* Bootstrap overrides */
.card { }
.modal { }
.btn-primary { }
/* Custom styling */
.admin-header { }
.table-responsive { }
```

---

### TAREA 6: Limpiar Backend (Python) - Código Muerto (30 min)

**Archivo:** `app/routes/admin_routes.py`

**Buscar:**

1. **Imports no usados**
```python
# ANTES
from flask import Blueprint, render_template, request, session, redirect, url_for, flash
from app.database import execute_query, execute_query_single, execute_insert_return_id, execute_update
from app.models.usuario_model import Solicitud, Cupo, CupoDiario
from app.models.usuario_model import UnidadFuncional
from app.models.usuario_model import UsuarioSolicitud
# ... 20 imports

# DESPUÉS (eliminar los no usados)
from flask import Blueprint, render_template, request, session, redirect, url_for
from app.database import execute_query, execute_query_single, execute_insert_return_id, execute_update
from app.models.usuario_model import Solicitud, Cupo, CupoDiario
```

**Cómo verificar:**
- Si `flash` nunca se usa → ELIMINAR
- Si `UnidadFuncional` nunca se llama → ELIMINAR

2. **Funciones privadas no usadas**
```python
def _audit_admin_change(accion, entidad, entidad_id=None, payload=None):
    # ← Verificar si se llama en el archivo

def _is_admin_master_session():
    # ← Verificar si se llama en el archivo
    
def _unused_function():
    # ← Si nunca se llama → ELIMINAR
```

3. **Rutas legacy redundantes**
```python
# VERIFICA si aún se necesita:
@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Ruta legacy de login admin: redirige al login unificado."""
    if request.method == "GET":
        return redirect(url_for("auth.login_general"), code=302)
    return redirect(url_for("auth.login_general"), code=307)

# ← Si NUNCA se llama desde frontend, ELIMINAR o comentar
```

---

### TAREA 7: Actualizar .gitignore (10 min)

**Archivo:** `.gitignore` (crear si no existe)

```bash
# Test files
*.test.js
coverage.json
coverage_out.txt
test_results.txt
smoke_auth_cookie.txt
tests/

# Python
__pycache__/
*.pyc
*.pyo
venv/
.env
*.egg-info/

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# OS
.DS_Store
Thumbs.db

# App temporary files
*.log
temp/
tmp/
```

**Verificar que el archivo anterior (`admin_configuracion.html`) esté en .gitignore:**
```
templates/admin_configuracion.html
```

---

### TAREA 8: Documentar Cambios (10 min)

**Crear/Actualizar:** `CHANGELOG.md`

```markdown
# Changelog

## [2.0.0] - 2026-05-06 - REFACTORIZACIÓN MODULAR Y LIMPIEZA

### Agregado
- ✅ Módulo base centralizado: `admin_configuracion_base.js`
- ✅ 9 templates de configuración separados (Usuarios, Roles, Ajustes, Catálogos, etc.)
- ✅ Validación de datos en backend (emails, horas, códigos)
- ✅ Caching en cliente para reducir requests
- ✅ Mejor manejo de errores con fetchJson centralizado

### Cambiado
- 🔄 Template monolítico dividido en 9 módulos independientes
- 🔄 JavaScript de configuración dividido en 5 módulos especializados
- 🔄 Rutas admin ahora renderizan templates específicos

### Removido
- ❌ `templates/admin_configuracion.html` (monolítico)
- ❌ `static/js/admin_configuracion.js` (original)
- ❌ Código duplicado (~2,000 líneas)
- ❌ Archivos de test: `admin_*.test.js`, `coverage.json`, `test_results.txt`
- ❌ Funciones no utilizadas en módulos

### Arreglado
- 🔧 Validaciones solo en frontend → Ahora también en backend
- 🔧 Memory leaks potenciales → Implementado caching con TTL
- 🔧 Código muerto → Limpiado

### Seguridad
- ✅ XSS prevention centralizado en `escapeHtml()`
- ✅ CSRF token manejado en `fetchJson()`
- ✅ Validación de entrada en backend
- ✅ Rate limiting mantenido

## [1.0.0] - 2026-04-13 - Lanzamiento Inicial
```

---

## 📊 VERIFICACIÓN FINAL

Después de completar todas las tareas, ejecutar:

```bash
# 1. Verificar que no hay archivos de test
find . -name "*.test.js" -o -name "coverage*" -o -name "test_*" | grep -v node_modules

# 2. Verificar que los 9 templates existen
ls templates/admin_configuracion_*.html | wc -l  # Debe mostrar 9

# 3. Verificar que el archivo antiguo se eliminó
ls templates/admin_configuracion.html 2>/dev/null || echo "✅ Eliminado correctamente"

# 4. Verificar que los módulos nuevos existen
ls static/js/admin_configuracion_*.js | wc -l  # Debe mostrar 6 (5 + 1 base)

# 5. Contar líneas de código (antes vs después)
wc -l static/js/admin_configuracion_*.js | tail -1
# Antes: ~2500 líneas
# Después: ~1200 líneas (reducción del 50%)

# 6. No hay referencias a admin_configuracion.js antiguo
grep -r "admin_configuracion\.js" templates/ || echo "✅ No hay referencias obsoletas"
```

---

## ✅ CHECKLIST FINAL

- [ ] Eliminar todos los archivos de test y coverage
- [ ] Eliminar template monolítico antiguo (`admin_configuracion.html`)
- [ ] Eliminar módulo JavaScript antiguo (`admin_configuracion.js`)
- [ ] Eliminar código muerto (funciones, variables no utilizadas)
- [ ] Eliminar comentarios obsoletos
- [ ] Eliminar CSS no utilizado
- [ ] Eliminar imports no usados en Python
- [ ] Actualizar .gitignore
- [ ] Crear/Actualizar CHANGELOG.md
- [ ] Ejecutar verificación final
- [ ] Hacer commit: "chore: cleanup and refactoring"

---

## 📊 RESULTADO ESPERADO

| Métrica | Antes | Después | Reducción |
|---------|-------|---------|-----------|
| Líneas JavaScript | ~2,500 | ~1,200 | 52% |
| Archivos test/coverage | 10+ | 0 | 100% |
| Código duplicado | ~2,000 líneas | 0 líneas | 100% |
| Funciones no usadas | 15+ | 0 | 100% |
| Tamaño descargado (JS) | ~85 KB | ~42 KB | 50% |
| Claridad del código | 🔴 | 🟢 | +++ |

---

## 🎯 SIGUIENTE PASO

Después de completar:
1. ✅ Correcciones Críticas (Prompt 1)
2. ✅ Limpieza General (Prompt 2)
3. → Hacer commit final
4. → Testing completo
5. → Desplegar a producción

---

**Estado:** Listo para ejecutar  
**Autor:** Arquitecto Senior  
**Duración total combinada:** 6-8 horas
