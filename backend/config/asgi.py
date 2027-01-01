import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_app = get_asgi_application()

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.urls import path

from desk.live import Live

router = ProtocolTypeRouter(
    {
        "http": django_app,
        "websocket": AllowedHostsOriginValidator(
            AuthMiddlewareStack(
                URLRouter(
                    [
                        path(route, Live.as_asgi())
                        for route in (
                            "ws/me/",
                            "ws/apps/<int:app>/",
                            "ws/apps/<int:app>/<int:number>/",
                        )
                    ]
                )
            )
        ),
    }
)

from desk.protocol import endpoint, transport


async def application(scope, receive, send):
    if scope["type"] == "lifespan":
        return await transport(scope, receive, send)
    if scope["type"] == "http" and scope["path"] == "/mcp":
        return await endpoint(scope, receive, send)
    return await router(scope, receive, send)
