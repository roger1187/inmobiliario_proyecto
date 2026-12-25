"""Mensajes que el portal envía por correo y el contrato de quien los envía."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class NotificationStatus(StrEnum):
    """Qué pasó con el correo que acompaña a un cambio."""

    SENT = "sent"
    NOT_CONFIGURED = "not_configured"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class EmailMessage:
    """Un correo de texto simple.

    Attributes:
        to: dirección del destinatario.
        subject: asunto.
        body: texto del mensaje.
        cc: direcciones que reciben copia (por ejemplo, el administrador que hizo el cambio).
        html: versión con formato del mismo mensaje; ``body`` queda como texto alternativo.
    """

    to: str
    subject: str
    body: str
    cc: tuple[str, ...] = ()
    html: str | None = None


class EmailSender(Protocol):
    """Envía correos."""

    def send(self, message: EmailMessage) -> None:
        """Envía un correo.

        Args:
            message: el correo a enviar.

        Raises:
            EmailNotConfigured: si no hay un servidor de correo configurado.
            EmailDeliveryFailed: si el servidor no lo aceptó.
        """
        ...
