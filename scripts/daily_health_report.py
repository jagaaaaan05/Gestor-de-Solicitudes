"""Reporte diario simple de salud desde logs y estado de DB."""
import glob
import json
import os
from datetime import datetime
import re
import sys

sys.path.insert(0, "c:\\dev\\gestor_solicitudes")

from app.database import test_connection

ROOT = r"c:\dev\gestor_solicitudes"
LOGS_DIR = os.path.join(ROOT, "logs")


def read_last_lines(path, max_lines=5000):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
    return lines[-max_lines:]


def main():
    today = datetime.now().strftime("%Y_%m_%d")
    files = glob.glob(os.path.join(LOGS_DIR, f"*_{today}.log"))

    counters = {
        "error_lines": 0,
        "warning_lines": 0,
        "login_failed": 0,
        "csrf_invalid": 0,
        "status_4xx_mentions": 0,
        "status_5xx_mentions": 0,
    }

    p4 = re.compile(r"\b4\d\d\b")
    p5 = re.compile(r"\b5\d\d\b")

    for path in files:
        for line in read_last_lines(path):
            up = line.upper()
            if " - ERROR - " in up:
                counters["error_lines"] += 1
            if " - WARNING - " in up:
                counters["warning_lines"] += 1
            if "INTENTO FALLIDO DE LOGIN" in up:
                counters["login_failed"] += 1
            if "CSRF INVALIDO" in up:
                counters["csrf_invalid"] += 1
            if p4.search(line):
                counters["status_4xx_mentions"] += 1
            if p5.search(line):
                counters["status_5xx_mentions"] += 1

    db_up = bool(test_connection())

    status = "OK"
    alerts = []
    if not db_up:
        status = "DEGRADED"
        alerts.append("Base de datos sin conexión")
    if counters["error_lines"] > 20:
        status = "DEGRADED"
        alerts.append("Más de 20 líneas ERROR en logs del día")
    if counters["login_failed"] > 30:
        alerts.append("Picos de intentos fallidos de login")

    report = {
        "generated_at": datetime.now().isoformat(),
        "status": status,
        "db_up": db_up,
        "log_files_analyzed": files,
        "metrics": counters,
        "alerts": alerts,
    }

    os.makedirs(LOGS_DIR, exist_ok=True)
    out = os.path.join(LOGS_DIR, f"daily_health_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(f"Estado general: {status}")
    print(f"DB up: {db_up}")
    print(f"Errores: {counters['error_lines']} | Warnings: {counters['warning_lines']}")
    print(f"Logins fallidos: {counters['login_failed']} | CSRF inválido: {counters['csrf_invalid']}")
    print(f"Reporte: {out}")

    if status != "OK":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
