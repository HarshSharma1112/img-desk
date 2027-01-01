from django.urls import path

from accounts import views
from desk import views as desk
from desk.tokens import tokens
from health.views import readiness

urlpatterns = [path("api/health/", readiness)]
urlpatterns += [
    path("api/channel/start/", views.oauth),
    path("api/channel/callback/", views.oauth),
    path("api/auth/<str:action>/", views.auth),
    path("api/me/", views.me),
    path("api/apps/<int:app>/members/", views.members),
]
base = "api/apps/<int:app>/"
urlpatterns += [
    path(base + "issues/", desk.issues),
    path(base + "issues/<int:number>/", desk.issues),
    path(base + "mine/", desk.issues, {"view": "mine"}),
    path(base + "board/", desk.issues, {"view": "board"}),
    path(base + "issues/<int:number>/files/<int:file>/", desk.download),
    path(base + "labels/", desk.labels),
]
urlpatterns += [
    path(base + "issues/<int:number>/comments/", desk.conversation),
    path("api/notifications/", desk.notices),
]
urlpatterns.append(path(base + "issues/<int:number>/incident/", desk.incident))
urlpatterns += [
    path(base + "issues/<int:number>/workbook/", desk.book),
    path(base + "knowledge/<str:kind>/", desk.knowledge),
]
urlpatterns.append(path("api/tokens/", tokens))
