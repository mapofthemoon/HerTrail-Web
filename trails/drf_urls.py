from rest_framework.routers import DefaultRouter

from .drf_views import TrailViewSet, GroupHikeViewSet

router = DefaultRouter()

router.register(
    "trails",
    TrailViewSet,
    basename="api-trail"
)

router.register(
    "hikes",
    GroupHikeViewSet,
    basename="api-hike"
)

urlpatterns = router.urls