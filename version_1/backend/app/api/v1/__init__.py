"""Versión 1 de la API (prefijo ``/api/v1``)."""

from fastapi import APIRouter

from app.api.v1 import catalog, health

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(catalog.router)
