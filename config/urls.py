from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("trails.auth_urls")),
    path("api/v2/", include("trails.drf_urls")),
    path("api/safety/", include("trails.safety_urls")),
    path("", lambda request: JsonResponse({"service": "HerTrail API", "status": "ok"})),
]
