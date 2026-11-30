from django.db import transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status, viewsets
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
        serializer.save(owner=self.request.user)


class BuddyWatchViewSet(viewsets.ModelViewSet):
    serializer_class = BuddyWatchSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return BuddyWatch.objects.select_related(
            "plan"
        ).filter(
            plan__owner=self.request.user
        ).order_by("id")