from rest_framework.routers import DefaultRouter

from .drf_views import (
    TrailViewSet,
    GroupHikeViewSet,
    HikeParticipantViewSet,
    SafetyPlanViewSet,
    BuddyWatchViewSet,
)

router = DefaultRouter()

router.register("trails", TrailViewSet, basename="trail")
router.register("hikes", GroupHikeViewSet, basename="hike")
router.register(
    "registrations",
    HikeParticipantViewSet,
    basename="registration"
)
router.register(
    "safety-plans",
    SafetyPlanViewSet,
    basename="safety-plan"
)
router.register(
    "buddy-watches",
    BuddyWatchViewSet,
    basename="buddy-watch"
)

urlpatterns = router.urls