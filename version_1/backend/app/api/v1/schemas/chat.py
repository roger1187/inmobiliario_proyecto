"""Entrada y salida de las rutas del chat del asistente."""

from pydantic import BaseModel, Field

from app.domain.chat import ChatMessage, ChatRender

MAX_BODY_CHARACTERS = 2000


class ChatRequestSchema(BaseModel):
    """Pedido que escribe el agente."""

    message: str = Field(max_length=MAX_BODY_CHARACTERS)


class ChatRenderSchema(BaseModel):
    """Imagen generada por un pedido del chat."""

    id: int
    name: str
    status: str
    img: str | None = None
    error: str | None = None
    added: bool

    @classmethod
    def from_domain(cls, render: ChatRender) -> "ChatRenderSchema":
        """Convierte una imagen del chat del dominio a su forma de salida.

        Args:
            render: imagen del dominio.

        Returns:
            La imagen lista para serializarse.
        """
        return cls(
            id=render.id,
            name=render.name,
            status=render.status.value,
            img=render.image_path,
            error=render.error,
            added=render.added,
        )


class ChatMessageSchema(BaseModel):
    """Mensaje del chat; el del asistente puede traer una imagen."""

    id: int
    role: str
    text: str
    render: ChatRenderSchema | None = None


class ChatSchema(BaseModel):
    """Chat de un ambiente."""

    messages: list[ChatMessageSchema]

    @classmethod
    def from_domain(cls, messages: list[ChatMessage]) -> "ChatSchema":
        """Convierte los mensajes del dominio a su forma de salida.

        Args:
            messages: mensajes del dominio, del más antiguo al más nuevo.

        Returns:
            El chat listo para serializarse.
        """
        return cls(
            messages=[
                ChatMessageSchema(
                    id=message.id,
                    role=message.role.value,
                    text=message.text,
                    render=ChatRenderSchema.from_domain(message.render) if message.render else None,
                )
                for message in messages
            ]
        )
