"""Versión 1 de la API (prefijo ``/api/v1``)."""

from fastapi import APIRouter

from app.api.v1 import auth, catalog, chat, health, projects, typologies

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(catalog.router)
router.include_router(projects.router)
router.include_router(typologies.router)
router.include_router(chat.router)
