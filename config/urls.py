from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),

    path("api/auth/", include("trails.auth_urls")),

    path("api/v2/", include("trails.drf_urls")),

    path("", include("trails.urls")),
]