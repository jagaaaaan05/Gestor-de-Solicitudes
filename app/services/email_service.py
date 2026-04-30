"""
Servicio de envío de correos electrónicos
Gestiona notificaciones por email
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv
from KERNEL.logger import email_logger

# Carga variables de entorno desde .env, incluso si ya existen en el entorno
load_dotenv(override=True)

SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.office365.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")

def enviar_notificacion_solicitud(destinatario, solicitud_data):
    """
    Envía notificación de solicitud registrada
    
    Args:
        destinatario: Email del destinatario
        solicitud_data: Dictionary con datos de la solicitud
        
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    try:
        # Validar que el correo esté configurado
        if not EMAIL_USER or not EMAIL_PASSWORD:
            email_logger.warning("Credenciales SMTP no configuradas en .env")
            return False
        
        # Crear mensaje
        asunto = f"Nueva Solicitud Registrada - ID: {solicitud_data.get('id', 'N/A')}"
        
        cuerpo_html = f"""
        <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                    .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                    .header {{ background-color: #1a73e8; color: white; padding: 20px; border-radius: 5px 5px 0 0; }}
                    .content {{ background-color: #f9f9f9; padding: 20px; border-radius: 0 0 5px 5px; }}
                    .detail {{ margin: 10px 0; }}
                    .label {{ font-weight: bold; color: #333; }}
                    .footer {{ margin-top: 20px; font-size: 12px; color: #666; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h2>Nueva Solicitud Registrada</h2>
                    </div>
                    <div class="content">
                        <p>Una nueva solicitud ha sido registrada en el sistema.</p>
                        
                        <div class="detail">
                            <span class="label">ID Solicitud:</span> {solicitud_data.get('id', 'N/A')}
                        </div>
                        
                        <div class="detail">
                            <span class="label">Unidad:</span> {solicitud_data.get('unidad', 'N/A')}
                        </div>
                        
                        <div class="detail">
                            <span class="label">Usuarios Registrados:</span> {solicitud_data.get('cantidad_usuarios', 'N/A')}
                        </div>
                        
                        <div class="detail">
                            <span class="label">Fecha:</span> {solicitud_data.get('fecha', 'N/A')}
                        </div>
                        
                        <div class="detail">
                            <span class="label">Usuario Creador:</span> {solicitud_data.get('usuario_creador', 'N/A')}
                        </div>
                        
                        <div class="detail">
                            <span class="label">Estado:</span> {solicitud_data.get('estado', 'Pendiente')}
                        </div>
                        
                        <div class="footer">
                            <p>Por favor revisar el sistema para más detalles.</p>
                            <p>Este es un correo automático, por favor no responda a esta dirección.</p>
                        </div>
                    </div>
                </div>
            </body>
        </html>
        """
        
        # Crear objeto de mensaje
        mensaje = MIMEMultipart("alternative")
        mensaje["Subject"] = asunto
        mensaje["From"] = EMAIL_USER
        mensaje["To"] = destinatario
        
        # Adjuntar versión de texto plano y HTML
        cuerpo_texto = f"""
        Nueva Solicitud Registrada
        ID Solicitud: {solicitud_data.get('id', 'N/A')}
        Unidad: {solicitud_data.get('unidad', 'N/A')}
        Usuarios: {solicitud_data.get('cantidad_usuarios', 'N/A')}
        Fecha: {solicitud_data.get('fecha', 'N/A')}
        Estado: {solicitud_data.get('estado', 'Pendiente')}
        """
        
        mensaje.attach(MIMEText(cuerpo_texto, "plain"))
        mensaje.attach(MIMEText(cuerpo_html, "html"))
        
        # Enviar correo
        servidor = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        servidor.starttls()
        servidor.login(EMAIL_USER, EMAIL_PASSWORD)
        servidor.send_message(mensaje)
        servidor.quit()
        
        email_logger.info(f"Correo enviado a {destinatario}")
        return True
    
    except smtplib.SMTPAuthenticationError as e:
        email_logger.error(f"Error de autenticación SMTP: {e}")
        return False
    except smtplib.SMTPException as e:
        email_logger.error(f"Error SMTP: {e}")
        return False
    except Exception as e:
        email_logger.error(f"Error envi ando correo: {e}")
        return False

def enviar_confirmacion_solicitud(destinatario, solicitud_id):
    """
    Envía confirmación de solicitud al usuario
    
    Args:
        destinatario: Email del destinatario
        solicitud_id: ID de la solicitud
        
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    try:
        asunto = f"Solicitud Confirmada - ID: {solicitud_id}"
        
        cuerpo_html = f"""
        <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                    .success {{ color: #28a745; font-size: 18px; font-weight: bold; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <h2>¡Solicitud Registrada Exitosamente!</h2>
                    <p class="success">ID: {solicitud_id}</p>
                    <p>Su solicitud ha sido registrada en el sistema.</p>
                    <p>Puede hacer seguimiento de su solicitud usando el ID proporcionado.</p>
                </div>
            </body>
        </html>
        """
        
        mensaje = MIMEMultipart("alternative")
        mensaje["Subject"] = asunto
        mensaje["From"] = EMAIL_USER
        mensaje["To"] = destinatario
        
        cuerpo_texto = f"Solicitud Confirmada\\nID: {solicitud_id}"
        mensaje.attach(MIMEText(cuerpo_texto, "plain"))
        mensaje.attach(MIMEText(cuerpo_html, "html"))
        
        servidor = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        servidor.starttls()
        servidor.login(EMAIL_USER, EMAIL_PASSWORD)
        servidor.send_message(mensaje)
        servidor.quit()
        
        email_logger.info(f"Correo de confirmación enviado a {destinatario}")
        return True
    
    except Exception as e:
        email_logger.error(f"Error enviando confirmación: {e}")
        return False

def enviar_error_notificacion(admin_email, error_message, solicitud_id=None):
    """
    Envía notificación de error al administrador
    
    Args:
        admin_email: Email del administrador
        error_message: Mensaje de error
        solicitud_id: ID de la solicitud (opcional)
        
    Returns:
        True si se envió exitosamente, False en caso contrario
    """
    try:
        asunto = f"Error en Solicitud" + (f" {solicitud_id}" if solicitud_id else "")
        
        cuerpo = f"""
        Error en el procesamiento de solicitud{f' {solicitud_id}' if solicitud_id else ''}
        
        Error: {error_message}
        
        Por favor revisar el sistema.
        """
        
        mensaje = MIMEText(cuerpo)
        mensaje["Subject"] = asunto
        mensaje["From"] = EMAIL_USER
        mensaje["To"] = admin_email
        
        servidor = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        servidor.starttls()
        servidor.login(EMAIL_USER, EMAIL_PASSWORD)
        servidor.send_message(mensaje)
        servidor.quit()
        
        email_logger.info(f"Correo de error enviado a {admin_email}")
        return True
    
    except Exception as e:
        email_logger.error(f"Error enviando notificación de error: {e}")
        return False