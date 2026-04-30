$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = "c:/dev/gestor_solicitudes/venv/Scripts/python.exe"

Write-Host "[1/3] Ejecutando pruebas de regresion..."
& $python "scripts/test_regression_error_flows.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/3] Ejecutando checklist post-deploy..."
& $python "scripts/post_deploy_check.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/3] Generando reporte de salud diario..."
& $python "scripts/daily_health_report.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "VALIDACION COMPLETA: OK"
exit 0
