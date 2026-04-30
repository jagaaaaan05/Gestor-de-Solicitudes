"""Punto de entrada principal para ejecutar la aplicación."""

from KERNEL.app import app

if __name__ == "__main__":
    app.run(
        host=app.config.get("APP_HOST", "0.0.0.0"),
        port=app.config.get("APP_PORT", 5000),
        debug=app.config.get("DEBUG", False),
    )
