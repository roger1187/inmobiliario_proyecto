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

    def verify(self, password_hash: str, password: str) -> bool:
        """Comprueba una clave contra un hash.

        Args:
            password_hash: hash guardado.
            password: clave en texto plano a comprobar.

        Returns:
            ``True`` si la clave corresponde al hash; ``False`` en cualquier otro caso.
        """
        ...
