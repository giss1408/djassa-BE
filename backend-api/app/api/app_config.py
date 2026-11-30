from fastapi import APIRouter

from ..core.app_config import current_config, resolve_app_config

router = APIRouter(tags=["configuration"])


@router.get("/app-config")
async def app_config(app: str = "", platform: str = ""):
    """Public: the apps ask before anyone signs in. Nothing here is secret."""
    return resolve_app_config(current_config(), app, platform)
