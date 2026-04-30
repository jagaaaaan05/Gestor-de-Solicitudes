"""Arranque recomendado en producción con Waitress."""

from waitress import serve
from KERNEL.app import app


if __name__ == "__main__":
    host = app.config.get("APP_HOST", "0.0.0.0")
    port = int(app.config.get("APP_PORT", 5000))
    threads = int(app.config.get("WAITRESS_THREADS", 8))
    serve(app, host=host, port=port, threads=threads)
