"""Hash de claves con Argon2."""

from argon2 import PasswordHasher as _Argon2
from argon2.exceptions import InvalidHashError, VerificationError


class Argon2PasswordHasher:
    """Calcula hashes Argon2id con los parámetros por defecto de ``argon2-cffi``."""

    def __init__(self) -> None:
        """Crea el hasher."""
        self._argon2 = _Argon2()

    def hash(self, password: str) -> str:
        """Calcula el hash de una clave (con sal aleatoria incluida).

        Args:
            password: clave en texto plano.

        Returns:
            El hash en formato ``$argon2id$…``.
        """
        return self._argon2.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        """Comprueba una clave contra un hash.

        Args:
            password_hash: hash guardado.
            password: clave en texto plano a comprobar.

        Returns:
            ``True`` si la clave corresponde; ``False`` si no coincide o el hash es inválido.
        """
        try:
            return self._argon2.verify(password_hash, password)
        except (VerificationError, InvalidHashError):
            return False
