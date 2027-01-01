from django.urls import path

from accounts import views
from health.views import readiness

urlpatterns = [path("api/health/", readiness)]
urlpatterns += [
    path("api/channel/start/", views.oauth),
    path("api/channel/callback/", views.oauth),
    path("api/auth/<str:action>/", views.auth),
    path("api/me/", views.me),
    path("api/apps/<int:app>/members/", views.members),
]
