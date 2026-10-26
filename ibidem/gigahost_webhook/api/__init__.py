from fastapi import APIRouter

from . import challenges, discovery, probes

router = APIRouter()
router.include_router(probes.router)
router.include_router(discovery.router)
router.include_router(challenges.router)
