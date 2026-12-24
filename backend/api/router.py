"""Central router registration combining modular v1 routers and canonical fireline domain routers."""

from __future__ import annotations

from fastapi import FastAPI

from backend.api.v1 import contain, prevent, react, simulation, system


def register_routers(app: FastAPI) -> None:
    """Attach all public HTTP and WebSocket routers preserving exact URL paths."""
    app.include_router(system.router)
    app.include_router(prevent.router)
    app.include_router(react.router)
    app.include_router(simulation.router)
    app.include_router(contain.router)

    # Canonical domain routers implemented under fireline/ (zero duplication)
    from fireline.blackout.api import router as blackout_router
    from fireline.contain_interactive.api import router as contain_interactive_router
    from fireline.prevent_geospatial.api import router as prevent_geo_router
    from fireline.react_historical.api import router as react_hist_router
    from fireline.react_satellite.api import router as react_sat_router

    app.include_router(blackout_router)
    app.include_router(prevent_geo_router)
    app.include_router(react_hist_router)
    app.include_router(react_sat_router)
    app.include_router(contain_interactive_router)
