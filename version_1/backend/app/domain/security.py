"""Interfaces de seguridad que implementa la infraestructura."""

from typing import Protocol


class PasswordHasher(Protocol):
    """Convierte una clave en un hash seguro."""

    def hash(self, password: str) -> str:
        """Calcula el hash de una clave.

        Args:
            password: clave en texto plano.

        Returns:
            El hash, apto para guardarse en la base de datos.
        """
        ...
