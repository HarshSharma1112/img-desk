"""Local-only alternative ASGI entry point for the synthetic SDK experiment."""

from contextlib import asynccontextmanager

from config.asgi import application as django_app
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.routing import Mount

sdk = FastMCP("Foundation probe", stateless_http=True, json_response=True)


@sdk.tool()
def sample() -> str:
    """Return the fixed foundation fixture."""
    return "synthetic-ready"


@asynccontextmanager
async def lifespan(app):
    async with sdk.session_manager.run():
        yield


application = Starlette(
    routes=[Mount("/probe", app=sdk.streamable_http_app()), Mount("/", app=django_app)],
    lifespan=lifespan,
)
