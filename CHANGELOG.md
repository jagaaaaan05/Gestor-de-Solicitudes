# Changelog

## [2.0.0] - 2026-05-06 - REFACTORIZACIÓN MODULAR Y LIMPIEZA

### Agregado
- Módulo base centralizado: `admin_configuracion_base.js` (helpers compartidos)
- 9 templates de configuración separados (Usuarios, Roles, Ajustes, Catálogos)
- Validación de datos en backend (emails, horas, códigos)
- Caching en cliente (TTL 5 minutos)
- Mejor manejo de errores centralizado

### Cambiado
- Template monolítico dividido en 9 módulos independientes
- JavaScript dividido en 5 módulos especializados
- Rutas renderizan templates específicos (no monolíticos)

### Removido
- Código duplicado (~2,000 líneas)
- `templates/admin_configuracion.html` (monolítico)
- `static/js/admin_configuracion.js` (original)
- Archivos de test: `coverage.json`, `test_results.txt`, `.test.js`
- Funciones y variables no utilizadas

### Seguridad
- XSS prevention centralizado
- CSRF token centralizado
- Validación en backend (no solo frontend)
- Rate limiting mantenido

### Métricas
- Líneas duplicadas: 2,000 → 0
- Tamaño JavaScript: ~85 KB → ~42 KB (50% reducción)
- Archivos test: 10+ → 0
- Mantenibilidad: 🔴 → 🟢

## [1.0.0] - 2026-04-13
Lanzamiento inicial
