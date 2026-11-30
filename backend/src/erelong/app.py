"""The application: wires settings, database, login, the live-update channel and the web app."""

import asyncio
import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from erelong import __version__
from erelong.api import household, live, misc, session, setup
from erelong.config import Settings
from erelong.db import make_engine
from erelong.events import EventBus
from erelong.features import KNOWN, Features
from erelong.middleware import SecurityMiddleware
from erelong.migrate import upgrade
from erelong.models import Household
from erelong.problems import install_problem_handlers
from erelong.security import SetupCode, Throttle
from erelong.web import WebApp

log = logging.getLogger("erelong")


def create_app(
    settings: Settings | None = None, extra_features: Mapping[str, str] | None = None
) -> FastAPI:
    settings = settings or Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = make_engine(settings.resolved_database_url)
    features = Features({**KNOWN, **(extra_features or {})}, settings.features)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.bus.bind(asyncio.get_running_loop())
        await asyncio.to_thread(upgrade, engine)
        with Session(engine) as db:
            has_household = bool(db.scalar(select(exists().where(Household.id.is_not(None)))))
        if not has_household:
            app.state.setup_code.issue()
        log.info("erelong %s (%s) is ready", __version__, settings.git_commit)
        yield
        engine.dispose()

    app = FastAPI(
        title="erelong",
        version=__version__,
        openapi_url="/api/v1/openapi.json",
        docs_url="/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.features = features
    app.state.bus = EventBus()
    app.state.setup_code = SetupCode()
    # In 15 minutes: 10 wrong tries per name, 20 per address (one server process).
    app.state.login_throttle = Throttle(limit=10, window=15 * 60)
    app.state.address_throttle = Throttle(limit=20, window=15 * 60)

    app.add_middleware(SecurityMiddleware, trusted_origins=settings.trusted_origins)
    install_problem_handlers(app)
    app.include_router(misc.router)
    app.include_router(setup.router)
    app.include_router(session.router)
    app.include_router(household.router)
    app.include_router(live.router)
    if settings.web_dir is not None and settings.web_dir.is_dir():
        app.mount("/", WebApp(settings.web_dir), name="web")
    return app
