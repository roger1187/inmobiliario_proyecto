"""Intérprete sin IA: usa el pedido del agente tal cual (cuando no hay clave de Claude)."""

from app.domain.chat import Interpretation, RoomContext

MAX_TITLE_LENGTH = 40
REPLY_TEMPLATE = (
    "Listo, preparé una versión según tu pedido: «{request}». "
    "Si te gusta, agrégala como alternativa."
)


class PlainRequestInterpreter:
    """Pasa el texto del agente directo al generador y responde con una frase fija."""

    def interpret(self, request: str, context: RoomContext) -> Interpretation:
        """Convierte el pedido en una interpretación sin enriquecerlo.

        Args:
            request: lo que escribió el agente.
            context: datos del ambiente (no se usan).

        Returns:
            Título (el comienzo del pedido), el pedido como instrucciones y una respuesta fija.
        """
        title = (
            request if len(request) <= MAX_TITLE_LENGTH else request[: MAX_TITLE_LENGTH - 1] + "…"
        )
        return Interpretation(
            title=title[:1].upper() + title[1:],
            instructions=request,
            reply=REPLY_TEMPLATE.format(request=request),
        )
