# Rollback Plan

## Objetivo
Recuperar servicio estable en menos de 30 minutos ante un despliegue fallido.

## Paso 1. Detener despliegue y congelar cambios
1. Detener servicio web actual.
2. Guardar evidencia de fallo: logs y request_id.

## Paso 2. Restaurar aplicación
1. Volver a la versión estable (release baseline).
2. Validar configuración segura de entorno:
- DEV_HOT_RELOAD=False
- TEMPLATES_AUTO_RELOAD=False
- STATIC_NO_CACHE=False

## Paso 3. Restaurar base de datos
1. Restaurar backup completo más reciente.
2. Si no hay restauración completa, ejecutar scripts idempotentes necesarios.

## Paso 4. Verificación mínima post-rollback
1. Ejecutar scripts/run_validation.ps1
2. Confirmar:
- Login responde
- Crear solicitud responde
- Panel admin responde

## Paso 5. Reapertura de servicio
1. Levantar servicio
2. Monitorear 30 min con logs y reporte diario

## Checklist rápido
- [ ] App restaurada
- [ ] DB restaurada
- [ ] Validaciones en verde
- [ ] Servicio disponible
- [ ] Incidente documentado
