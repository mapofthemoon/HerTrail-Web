from django.db import transaction
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status, viewsets
from rest_framework.exceptions import NotAuthenticated, ValidationError
from .browsing import BrowsePagination, TrailQuery, HikeQuery, validated, trails_matching
from rest_framework.decorators import action
from rest_framework.permissions import (
    BasePermission,
    SAFE_METHODS,
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
)
from rest_framework.response import Response

from .models import (
    Trail, GroupHike, HikeParticipant,
    SafetyPlan, BuddyWatch,
)

from .serializers import (
    TrailSerializer,
    GroupHikeSerializer,
    ParticipantPublicSerializer,
    ParticipantRegistrationSerializer,
    HikeParticipantSerializer,
    SafetyPlanSerializer,
    BuddyWatchSerializer,
)


class HikeOwnerOrReadOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        return (
            request.user.is_authenticated
            and (
                obj.created_by_id == request.user.id
                or request.user.is_staff
            )
        )


class TrailViewSet(viewsets.ModelViewSet):
    queryset = Trail.objects.all().order_by("id")
    serializer_class = TrailSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    pagination_class = BrowsePagination

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list":
            return trails_matching(qs, validated(self.request.query_params, TrailQuery))
        return qs

    def destroy(self, request, *args, **kwargs):
        trail = self.get_object()

        try:
            trail.delete()
        except ProtectedError:
            return Response(
                {"error": "Trail is used by another record."},
                status=status.HTTP_409_CONFLICT
            )

        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"])
    def hikes(self, request, pk=None):
        trail = self.get_object()

        hikes = GroupHike.objects.filter(
            trail=trail
        ).order_by("date", "meeting_time")

        return Response(
            GroupHikeSerializer(hikes, many=True).data
        )

    @action(detail=True, methods=["get"])
    def stats(self, request, pk=None):
        trail = self.get_object()

        return Response({
            "trail_id": trail.id,
            "trail_name": trail.name,
            "total_hikes": GroupHike.objects.filter(
                trail=trail
            ).count(),
            "total_registrations": HikeParticipant.objects.filter(
                hike__trail=trail
            ).count(),
        })

    @action(detail=False, methods=["get"])
    def difficulties(self, request):
        data = (
            Trail.objects.values("difficulty")
            .annotate(count=Count("id"))
            .order_by("difficulty")
        )
        return Response({"difficulties": list(data)})


class GroupHikeViewSet(viewsets.ModelViewSet):
    queryset = GroupHike.objects.select_related(
        "trail", "created_by"
    ).all().order_by("id")

    serializer_class = GroupHikeSerializer
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        HikeOwnerOrReadOnly,
    ]

    pagination_class = BrowsePagination

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action != "list":
            return qs
        params = validated(self.request.query_params, HikeQuery)
        if params.get("mine"):
            if not self.request.user.is_authenticated:
                raise NotAuthenticated()
            qs = qs.filter(created_by=self.request.user)
        if params.get("search"):
            q = params["search"]
            qs = qs.filter(Q(title__icontains=q) | Q(trail__name__icontains=q) |
                           Q(description__icontains=q))
        if "trail" in params:
            qs = qs.filter(trail_id=params["trail"])
        if params.get("upcoming"):
            qs = qs.filter(date__gte=timezone.localdate())
        return qs.order_by(params.get("ordering", "date"), "id")

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=["get"])
    def upcoming(self, request):
        hikes = self.get_queryset().filter(
            date__gte=timezone.localdate()
        ).order_by("date", "meeting_time")

        return Response(
            GroupHikeSerializer(hikes, many=True).data
        )

    @action(detail=True, methods=["get", "post"])
    def participants(self, request, pk=None):
        if request.method == "GET":
            hike = self.get_object()
            people = hike.participants.filter(
                show_in_list=True
            ).order_by("id")

            return Response(
                ParticipantPublicSerializer(
                    people, many=True
                ).data
            )

        serializer = ParticipantRegistrationSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            hike = get_object_or_404(
                GroupHike.objects.select_for_update(),
                pk=pk
            )

            if hike.date < timezone.localdate():
                return Response(
                    {"error": "This hike has passed."},
                    status=400
                )

            if hike.participants.filter(
                user=request.user
            ).exists():
                return Response(
                    {"error": "You already joined this hike."},
                    status=400
                )

            nickname = serializer.validated_data["nickname"]

            if hike.participants.filter(
                nickname__iexact=nickname
            ).exists():
                return Response(
                    {"error": "Nickname already registered."},
                    status=400
                )

            if hike.spots_left <= 0:
                return Response(
                    {"error": "This hike is full."},
                    status=400
                )

            participant = serializer.save(
                hike=hike,
                user=request.user
            )

        return Response(
            ParticipantRegistrationSerializer(
                participant
            ).data,
            status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["get"])
    def availability(self, request, pk=None):
        hike = self.get_object()

        return Response({
            "hike_id": hike.id,
            "title": hike.title,
            "max_spots": hike.max_spots,
            "registered": hike.participants.count(),
            "spots_left": hike.spots_left,
        })


class HikeParticipantViewSet(viewsets.ModelViewSet):
    serializer_class = HikeParticipantSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = HikeParticipant.objects.select_related(
            "hike", "user"
        ).all()

        if self.request.user.is_staff:
            return queryset.order_by("id")

        return queryset.filter(
            user=self.request.user
        ).order_by("id")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            hike = get_object_or_404(
                GroupHike.objects.select_for_update(),
                pk=serializer.validated_data["hike"].pk
            )

            if hike.date < timezone.localdate():
                raise ValidationError("This hike has passed.")
            if hike.participants.filter(
                user=request.user
            ).exists():
                return Response(
                    {"error": "Already registered."},
                    status=400
                )

            nickname = serializer.validated_data["nickname"]

            if hike.participants.filter(
                nickname__iexact=nickname
            ).exists():
                return Response(
                    {"error": "Nickname already registered."},
                    status=400
                )

            if hike.spots_left <= 0:
                return Response(
                    {"error": "Hike is full."},
                    status=400
                )

            participant = serializer.save(
                hike=hike,
                user=request.user
            )

        return Response(
            self.get_serializer(participant).data,
            status=status.HTTP_201_CREATED
        )


class SafetyPlanViewSet(viewsets.ModelViewSet):
    serializer_class = SafetyPlanSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SafetyPlan.objects.filter(
            owner=self.request.user
        ).order_by("id")

    def perform_create(self, serializer):
        from .notifications import notify_plan_created
        with transaction.atomic():
            plan = serializer.save(owner=self.request.user)
            BuddyWatch.objects.get_or_create(plan=plan)
        notify_plan_created(plan)

    def perform_update(self, serializer):
        # A completed plan is historical, not editable. A check-in has its own action.
        with transaction.atomic():
            plan = self.get_queryset().select_for_update().get(pk=serializer.instance.pk)
            # A user may always revoke tracking, even on an overdue plan.
            revoking = serializer.validated_data == {"location_sharing": False}
            if (plan.completed_at or plan.overdue_notification_at or plan.status == "overdue") and not revoking:
                raise ValidationError("Completed or overdue plans cannot be edited, except to revoke location sharing.")
            serializer.instance = plan
            serializer.save()

    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        from .notifications import notify_plan_completed
        with transaction.atomic():
            plan = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
            if plan.completed_at is None:
                plan.completed_at = timezone.now()
                plan.location_sharing = False
                plan.last_latitude = plan.last_longitude = plan.last_accuracy_m = plan.last_location_at = None
                plan.save(update_fields=["completed_at", "location_sharing", "last_latitude",
                                         "last_longitude", "last_accuracy_m", "last_location_at"])
                first = True
            else:
                first = False
        if first:
            notify_plan_completed(plan)
        return Response(self.get_serializer(plan).data)

    @action(detail=True, methods=["post"])
    def location(self, request, pk=None):
        from .serializers import LocationUpdateSerializer
        payload = LocationUpdateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        data = payload.validated_data
        with transaction.atomic():
            plan = get_object_or_404(self.get_queryset().select_for_update(), pk=pk)
            if plan.completed_at or not plan.location_sharing:
                raise ValidationError("Location sharing is not active for this plan.")
            # Late offline updates must never overwrite a newer stored point.
            if not plan.last_location_at or data["recorded_at"] >= plan.last_location_at:
                plan.last_latitude = data["latitude"]
                plan.last_longitude = data["longitude"]
                plan.last_accuracy_m = data.get("accuracy_m")
                plan.last_location_at = data["recorded_at"]
                plan.save(update_fields=["last_latitude", "last_longitude", "last_accuracy_m", "last_location_at"])
        return Response(self.get_serializer(plan).data)


class BuddyWatchViewSet(viewsets.ModelViewSet):
    serializer_class = BuddyWatchSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return BuddyWatch.objects.select_related(
            "plan"
        ).filter(
            plan__owner=self.request.user
        ).order_by("id")