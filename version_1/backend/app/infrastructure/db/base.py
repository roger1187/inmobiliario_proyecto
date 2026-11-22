"""Base declarativa de los modelos ORM."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Clase base de todos los modelos ORM; su ``metadata`` alimenta a Alembic."""
