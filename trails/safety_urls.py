from django.urls import path
from . import safety_views

urlpatterns = [
    path("check-due/", safety_views.check_due),
    path("buddy/<uuid:token>/", safety_views.buddy_status),
]
