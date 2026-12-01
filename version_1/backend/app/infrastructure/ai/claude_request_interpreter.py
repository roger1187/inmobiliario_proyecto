"""Intérprete con Claude: convierte el pedido del agente en instrucciones visuales ricas."""

import json
import logging
from pathlib import Path

import anthropic

from app.domain.chat import Interpretation, RoomContext
from app.domain.repositories import RequestInterpreter

SYSTEM_PROMPT_FILE = (
    Path(__file__).resolve().parents[2] / "application" / "prompts" / "request_interpreter.txt"
)
REQUEST_TIMEOUT_S = 30.0
MAX_RETRIES = 1
MAX_TITLE_LENGTH = 80
MAX_INSTRUCTIONS_LENGTH = 1500
MAX_REPLY_LENGTH = 400
USER_TEMPLATE = (
    "Tipología: {typology}\n"
    "Ambiente: {room} ({width} m × {length} m, {area} m²)\n"
    "Pedido del agente: «{request}»"
)

logger = logging.getLogger(__name__)


class ClaudeRequestInterpreter:
    """Le pide a Claude el título, las instrucciones y la respuesta; si falla, usa un respaldo."""

    def __init__(
        self, api_key: str, model_name: str, max_tokens: int, fallback: RequestInterpreter
    ) -> None:
        """Crea el intérprete.

        Args:
            api_key: clave de Anthropic.
            model_name: modelo de Claude (verifícalo en la documentación vigente).
            max_tokens: tope de tokens de la respuesta.
            fallback: intérprete que se usa si Claude falla o responde algo inválido.
        """
        self._client = anthropic.Anthropic(
            api_key=api_key, timeout=REQUEST_TIMEOUT_S, max_retries=MAX_RETRIES
        )
        self._model = model_name
        self._max_tokens = max_tokens
        self._fallback = fallback

    def interpret(self, request: str, context: RoomContext) -> Interpretation:
        """Interpreta y enriquece el pedido.

        Args:
            request: lo que escribió el agente.
            context: datos del ambiente.

        Returns:
            La interpretación de Claude; si Claude falla, la del intérprete de respaldo.
        """
        user_message = USER_TEMPLATE.format(
            typology=context.typology_name,
            room=context.room_name,
            width=context.width,
            length=context.length,
            area=context.area,
            request=request,
        )
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=SYSTEM_PROMPT_FILE.read_text(encoding="utf-8"),
                messages=[{"role": "user", "content": user_message}],
            )
            text = next(block.text for block in response.content if block.type == "text")
            return _parse(text)
        except (anthropic.AnthropicError, StopIteration, ValueError, OSError) as error:
            logger.warning(
                "Claude no pudo interpretar el pedido (%s); se usa el texto tal cual.",
                type(error).__name__,
            )
            return self._fallback.interpret(request, context)


def _parse(text: str) -> Interpretation:
    """Extrae el JSON de la respuesta de Claude.

    Raises:
        ValueError: si no hay un JSON con ``title``, ``instructions`` y ``reply`` de texto.
    """
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("la respuesta no contiene un JSON")
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("el JSON no es un objeto")
    values = [str(data.get(key) or "").strip() for key in ("title", "instructions", "reply")]
    if not all(values):
        raise ValueError("faltan title, instructions o reply")
    title, instructions, reply = values
    return Interpretation(
        title=title[:MAX_TITLE_LENGTH],
        instructions=instructions[:MAX_INSTRUCTIONS_LENGTH],
        reply=reply[:MAX_REPLY_LENGTH],
    )
