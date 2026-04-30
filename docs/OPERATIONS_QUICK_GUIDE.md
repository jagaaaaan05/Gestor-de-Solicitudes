# Operations Quick Guide

## 1) Crear credenciales
1. Ir a Configuración.
2. Abrir Asignación de credenciales.
3. Crear administrador o usuario operativo.
4. Asignar al menos un rol.

## 2) Asignar restricciones por unidad
1. Ir a Configuración.
2. Abrir Restricciones por unidad funcional.
3. Seleccionar usuario.
4. Asignar una o más unidades.

## 3) Publicar matriz semanal
1. Ir a Matriz Cupos.
2. Cargar/editar cupos por área y franja.
3. Publicar matriz.
4. Verificar disponibilidad en crear solicitud.

## 4) Diagnóstico de errores
1. Copiar request_id mostrado en modal de error.
2. Buscar request_id en logs de app.
3. Revisar error_code para guía de resolución.

## 5) Validación previa a cambios
Ejecutar:
- scripts/run_validation.ps1

## 6) Health diario
Ejecutar:
- python scripts/daily_health_report.py

Genera reporte JSON en logs con estado general y alertas.
