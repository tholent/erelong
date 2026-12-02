"""The application: wires settings, database, login, the live-update channel and the web app."""

import asyncio
import logging
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import exists, select
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from erelong import __version__
from erelong.api import (
    boards,
    cards,
    checklists,
    household,
    live,
    misc,
    pictures,
    session,
    setup,
    today,
)
from erelong.config import Settings
from erelong.db import make_engine
from erelong.events import EventBus
from erelong.features import KNOWN, Features
from erelong.middleware import ProxyWarning, SecurityMiddleware
from erelong.migrate import upgrade
from erelong.models import Household
from erelong.problems import install_problem_handlers
from erelong.security import NEW_SETUP_MESSAGE, SetupCode, Throttle
from erelong.web import WebApp

log = logging.getLogger("erelong")


def create_app(
    settings: Settings | None = None, extra_features: Mapping[str, str] | None = None
) -> FastAPI:
    settings = settings or Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = make_engine(settings.resolved_database_url)
    features = Features({**KNOWN, **(extra_features or {})}, settings.features)
    hosts = settings.host_names

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.bus.bind(asyncio.get_running_loop())
        await asyncio.to_thread(upgrade, engine)
        with Session(engine) as db:
            has_household = bool(db.scalar(select(exists().where(Household.id.is_not(None)))))
        if not has_household:
            app.state.setup_code.issue()
        elif settings.new_setup_code:
            app.state.recovery_code.issue()  # ADR-018: asked for with a flag, for this start only
        if hosts:
            log.info("erelong answers only to these host names: %s", ", ".join(hosts))
        else:
            log.warning(
                "No ERELONG_DOMAIN or ERELONG_ALLOWED_HOSTS is set, so erelong answers to any "
                "host name. Set ERELONG_DOMAIN to the name your family uses for it."
            )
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
    # Made only when ERELONG_NEW_SETUP_CODE is set and a household exists; until then it is empty,
    # and every guess at it fails exactly as a wrong code does.
    app.state.recovery_code = SetupCode(message=NEW_SETUP_MESSAGE, lifetime=60 * 60)
    # In 15 minutes (one server process): 10 wrong tries for one name from one address, 1000 for one
    # name from anywhere (so a stranger cannot keep a member out), 20 from one address in all.
    window = 15 * 60
    app.state.pair_throttle = Throttle(limit=10, window=window)
    app.state.name_throttle = Throttle(limit=1000, window=window)
    app.state.address_throttle = Throttle(limit=20, window=window)
    app.state.password_throttle = Throttle(limit=10, window=window)

    # The last one added is the outermost: the warning sees the visitor as the network does, then
    # the forwarded address and scheme are applied (from trusted proxies only), then the checks.
    app.add_middleware(SecurityMiddleware, trusted_origins=settings.trusted_origins)
    if hosts:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=settings.trusted_proxies)
    app.add_middleware(ProxyWarning, trusted=settings.trusted_proxies)
    install_problem_handlers(app)
    app.include_router(misc.router)
    app.include_router(setup.router)
    app.include_router(session.router)
    app.include_router(household.router)
    app.include_router(pictures.router)
    app.include_router(boards.router)
    app.include_router(cards.router)
    app.include_router(checklists.router)
    app.include_router(today.router)
    app.include_router(live.router)
    if settings.web_dir is not None and settings.web_dir.is_dir():
        app.mount("/", WebApp(settings.web_dir), name="web")
    return app
