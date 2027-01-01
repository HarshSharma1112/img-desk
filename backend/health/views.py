from django.conf import settings
from django.db import DatabaseError, connection
from redis import Redis, RedisError
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def readiness(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        with Redis.from_url(
            settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2
        ) as cache:
            cache.ping()
    except (DatabaseError, RedisError):
        return Response({"status": "unavailable"}, status=503)
    return Response({"status": "ready"})
