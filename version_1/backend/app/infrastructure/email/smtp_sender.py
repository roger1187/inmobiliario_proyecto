"""Envío de correos por SMTP, y un envío vacío para cuando no hay servidor configurado."""

import logging
import smtplib
from email.message import EmailMessage as MimeMessage

from app.domain.errors import EmailDeliveryFailed, EmailNotConfigured
from app.domain.notifications import EmailMessage

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 15


class SmtpEmailSender:
    """Envía correos con un servidor SMTP configurado en el ``.env``."""

    def __init__(
        self,
        host: str,
        port: int,
        sender: str,
        username: str = "",
        password: str = "",
        starttls: bool = True,
    ) -> None:
        """Crea el adaptador.

        Args:
            host: servidor SMTP.
            port: puerto del servidor.
            sender: dirección del remitente.
            username: usuario de autenticación; vacío si el servidor no la pide.
            password: clave de autenticación.
            starttls: si se cifra la conexión con STARTTLS.
        """
        self._host = host
        self._port = port
        self._sender = sender
        self._username = username
        self._password = password
        self._starttls = starttls

    def send(self, message: EmailMessage) -> None:
        """Envía un correo.

        Args:
            message: el correo a enviar.

        Raises:
            EmailDeliveryFailed: si el servidor no lo aceptó o no se pudo conectar.
        """
        mime = MimeMessage()
        mime["From"] = self._sender
        mime["To"] = message.to
        if message.cc:
            mime["Cc"] = ", ".join(message.cc)
        mime["Subject"] = message.subject
        mime.set_content(message.body)
        if message.html:
            mime.add_alternative(message.html, subtype="html")
        try:
            with smtplib.SMTP(self._host, self._port, timeout=SMTP_TIMEOUT_SECONDS) as server:
                if self._starttls:
                    server.starttls()
                if self._username:
                    server.login(self._username, self._password)
                server.send_message(mime)
        except (smtplib.SMTPException, OSError) as error:
            # Sin el destinatario ni el texto: son datos personales.
            logger.warning("No se pudo enviar un correo: %s", type(error).__name__)
            raise EmailDeliveryFailed from error


class NotConfiguredEmailSender:
    """Envío vacío: avisa que no hay servidor de correo configurado."""

    def send(self, message: EmailMessage) -> None:
        """No envía nada.

        Args:
            message: el correo que se quería enviar.

        Raises:
            EmailNotConfigured: siempre.
        """
        raise EmailNotConfigured
