"""Pruebas de regresion para flujos de error y metadatos de trazabilidad."""
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from KERNEL.app import create_app
from KERNEL.config import config_by_name


def _build_client():
    app = create_app(config_by_name.get("production"))
    app.config["TESTING"] = True
    return app.test_client()


def _login_with_permission(client, permission="solicitud.create"):
    with client.session_transaction() as sess:
        sess["auth_user"] = "tester"
        sess["auth_kind"] = "usuario"
        sess["usuario_id"] = 999
        sess["permissions"] = [permission]


def test_disponibilidad_requires_unidad_and_returns_structured_error():
    client = _build_client()
    _login_with_permission(client)

    response = client.get("/solicitud/api/disponibilidad?fecha=2026-04-14")
    payload = response.get_json() or {}

    assert response.status_code == 422, f"Esperado 422, recibido {response.status_code}"
    assert payload.get("status") == "validation_error", payload
    assert payload.get("error_code") == "DISPONIBILIDAD_UNIDAD_REQUERIDA", payload
    assert payload.get("request_id"), "No se devolvio request_id"



def test_disponibilidad_requires_franja_when_area_present():
    client = _build_client()
    _login_with_permission(client)

    response = client.get(
        "/solicitud/api/disponibilidad?unidad=Emasivo%2010&fecha=2026-04-14&area=Operacion"
    )
    payload = response.get_json() or {}

    assert response.status_code == 422, f"Esperado 422, recibido {response.status_code}"
    assert payload.get("status") == "error", payload
    assert payload.get("error_code") == "DISPONIBILIDAD_REQUIERE_FRANJA_PARA_AREA", payload
    assert payload.get("request_id"), "No se devolvio request_id"



def smoke_health_endpoint_responds_with_trace_header():
    client = _build_client()
    response = client.get("/healthz")

    # Puede ser 200 u 503 dependiendo del estado de la DB; ambos son válidos en smoke.
    assert response.status_code in (200, 503), f"Estado inesperado: {response.status_code}"
    assert response.headers.get("X-Request-Id"), "Falta X-Request-Id en respuesta"



def run_all():
    tests = [
        ("disponibilidad valida unidad requerida", test_disponibilidad_requires_unidad_and_returns_structured_error),
        ("disponibilidad valida franja para area", test_disponibilidad_requires_franja_when_area_present),
        ("smoke health conserva trazabilidad", smoke_health_endpoint_responds_with_trace_header),
    ]

    passed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"[OK] {name}")
            passed += 1
        except AssertionError as exc:
            print(f"[FAIL] {name}: {exc}")
        except Exception as exc:
            print(f"[ERROR] {name}: {exc}")

    total = len(tests)
    print(f"\\nResultado: {passed}/{total} pruebas aprobadas")
    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    run_all()
