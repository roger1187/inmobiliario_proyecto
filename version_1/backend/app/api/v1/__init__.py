"""Versión 1 de la API (prefijo ``/api/v1``)."""

from fastapi import APIRouter

from app.api.v1 import (
    agencies,
    auth,
    catalog,
    chat,
    clients,
    follow_up,
    health,
    projects,
    scenes,
    typologies,
    units,
    users,
    visibility,
)

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(agencies.router)
router.include_router(users.router)
router.include_router(catalog.router)
router.include_router(projects.router)
router.include_router(typologies.router)
router.include_router(units.router)
router.include_router(clients.router)
router.include_router(clients.portal_router)
router.include_router(follow_up.router)
router.include_router(chat.router)
router.include_router(visibility.router)
router.include_router(scenes.router)
