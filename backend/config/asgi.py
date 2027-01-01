import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_app = get_asgi_application()

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.urls import path

from desk.live import Live

application = ProtocolTypeRouter(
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
