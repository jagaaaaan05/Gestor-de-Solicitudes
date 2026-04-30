"""
Rutas principales de la aplicación
Maneja las páginas públicas
"""
from flask import Blueprint, render_template, session, redirect, url_for
from KERNEL.logger import app_logger

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@main_bp.route("/welcome")
def welcome():
    """Página de bienvenida pública. Si ya está autenticado va al menú."""
    if session.get("auth_user") or session.get("admin_id"):
        return redirect(url_for("main.menu"))
    return render_template("welcome.html")


@main_bp.route("/menu")
def menu():
    """Menú principal post-login con opciones según rol."""
    if not session.get("auth_user") and not session.get("admin_id"):
        return redirect(url_for("auth.login_general"))
    return render_template(
        "menu.html",
        permissions=session.get("permissions") or [],
        roles=session.get("roles") or [],
        auth_kind=session.get("auth_kind", ""),
        auth_user=session.get("auth_user", "Usuario"),
    )


@main_bp.route("/select_profile")
def select_profile():
    """Selección de perfil (legacy)"""
    return redirect(url_for("main.welcome"))


@main_bp.route("/select_unidad")
def select_unidad():
    """Selección de unidad (legacy)"""
    return redirect(url_for("main.welcome"))
