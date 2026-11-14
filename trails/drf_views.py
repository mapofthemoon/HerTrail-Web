from django.db import transaction
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Trail, GroupHike, HikeParticipant
from .serializers import (
    TrailSerializer,
    GroupHikeSerializer,
    ParticipantPublicSerializer,
    ParticipantRegistrationSerializer,
)


# API for hiking trails
class TrailViewSet(viewsets.ModelViewSet):
    queryset = Trail.objects.all().order_by("id")
    serializer_class = TrailSerializer
    permission_classes = [AllowAny]

    # Protect trails that are used by hikes or safety plans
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

    # GET /api/v2/trails/1/hikes/
    @action(detail=True, methods=["get"])
    def hikes(self, request, pk=None):
        trail = self.get_object()

        hikes = GroupHike.objects.filter(
            trail=trail
        ).order_by("date", "meeting_time")

        serializer = GroupHikeSerializer(hikes, many=True)
        return Response(serializer.data)

    # GET /api/v2/trails/1/stats/
    @action(detail=True, methods=["get"])
    def stats(self, request, pk=None):
        trail = self.get_object()

        hikes_count = GroupHike.objects.filter(
            trail=trail
        ).count()

        participants_count = HikeParticipant.objects.filter(
            hike__trail=trail
        ).count()

        return Response({
            "trail_id": trail.id,
            "trail_name": trail.name,
            "total_hikes": hikes_count,
            "total_registrations": participants_count
        })

    # GET /api/v2/trails/difficulties/
    @action(detail=False, methods=["get"])
    def difficulties(self, request):
        results = (
            Trail.objects
            .values("difficulty")
            .annotate(count=Count("id"))
            .order_by("difficulty")
        )

        return Response({"difficulties": list(results)})


# API for group hikes
class GroupHikeViewSet(viewsets.ModelViewSet):
    queryset = GroupHike.objects.select_related(
        "trail"
    ).all().order_by("id")

    serializer_class = GroupHikeSerializer
    permission_classes = [AllowAny]

    # GET /api/v2/hikes/upcoming/
    @action(detail=False, methods=["get"])
    def upcoming(self, request):
        hikes = self.get_queryset().filter(
            date__gte=timezone.localdate()
        ).order_by("date", "meeting_time")

        serializer = self.get_serializer(hikes, many=True)
        return Response(serializer.data)

    # GET and POST /api/v2/hikes/1/participants/
    @action(detail=True, methods=["get", "post"])
    def participants(self, request, pk=None):

        if request.method == "GET":
            hike = self.get_object()

            people = hike.participants.filter(
                show_in_list=True
            ).order_by("id")

            serializer = ParticipantPublicSerializer(
                people, many=True
            )
            return Response(serializer.data)

        serializer = ParticipantRegistrationSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        nickname = serializer.validated_data["nickname"]

        with transaction.atomic():
            hike = get_object_or_404(
                GroupHike.objects.select_for_update(),
                pk=pk
            )

            if hike.date < timezone.localdate():
                return Response(
                    {"error": "This hike has already passed."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if hike.participants.filter(
                nickname__iexact=nickname
            ).exists():
                return Response(
                    {"error": "Nickname already registered."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if hike.spots_left <= 0:
                return Response(
                    {"error": "This hike is full."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            participant = serializer.save(hike=hike)

        return Response(
            ParticipantRegistrationSerializer(
                participant
            ).data,
            status=status.HTTP_201_CREATED
        )

    # GET /api/v2/hikes/1/availability/
    @action(detail=True, methods=["get"])
    def availability(self, request, pk=None):
        hike = self.get_object()

        return Response({
            "hike_id": hike.id,
            "title": hike.title,
            "max_spots": hike.max_spots,
            "registered": hike.participants.count(),
            "spots_left": hike.spots_left
        })