"""Proponente de fichas que se usa cuando no hay clave de Anthropic."""

from collections.abc import Sequence

from app.domain.errors import BriefProposalUnavailable
from app.domain.scenes import RoomBrief


class UnconfiguredBriefProposer:
    """Avisa que Claude no está configurado, para que el administrador escriba la ficha."""

    def propose(self, prompt: str, images: Sequence[bytes]) -> RoomBrief:
        """Rechaza el pedido porque falta la clave de Anthropic.

        Args:
            prompt: instrucciones (no se usan).
            images: imágenes de la planta (no se usan).

        Raises:
            BriefProposalUnavailable: siempre.
        """
        raise BriefProposalUnavailable
