from django.urls import path

from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

from . import auth_views

urlpatterns = [
    path("signup/", auth_views.signup),
    path("login/", TokenObtainPairView.as_view()),
    path("token/refresh/", TokenRefreshView.as_view()),
    path("logout/", auth_views.logout),

    path("me/", auth_views.me),
    path(
        "change-password/",
        auth_views.change_password
    ),

    path("favorites/", auth_views.favorites),
    path(
        "favorites/<int:trail_id>/",
        auth_views.remove_favorite
    ),
]