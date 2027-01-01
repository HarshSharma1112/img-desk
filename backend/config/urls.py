from django.urls import path

from health.views import readiness

urlpatterns = [path("api/health/", readiness)]
