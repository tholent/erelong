from fastapi import APIRouter, Request
from sqlalchemy import text

from erelong import __version__
from erelong.api.schemas import FeaturesOut, HealthOut
from erelong.auth import Db
from erelong.config import Settings
from erelong.features import Features

router = APIRouter()


@router.get("/healthz", tags=["health"])
def healthz(request: Request, db: Db) -> HealthOut:
    """Reports the version and the git commit this build came from, so a session can check a running
    build against HEAD."""
    db.execute(text("SELECT 1"))
    settings: Settings = request.app.state.settings
    return HealthOut(status="ok", version=__version__, commit=settings.git_commit)


@router.get("/api/v1/features", tags=["features"])
def features(request: Request) -> FeaturesOut:
    """Which feature switches are on, for the web app to hide what is off."""
    features: Features = request.app.state.features
    return FeaturesOut(features=features.as_dict())
