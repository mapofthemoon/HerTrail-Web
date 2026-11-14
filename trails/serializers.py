from rest_framework import serializers
from django.utils import timezone

from .models import Trail, GroupHike, HikeParticipant


class TrailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Trail
        fields = [
            "id", "name", "location", "difficulty",
            "distance_km", "duration_minutes",
            "description", "latitude", "longitude"
        ]

    def validate_distance_km(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Distance must be greater than zero."
            )
        return value

    def validate_duration_minutes(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Duration must be greater than zero."
            )
        return value

    def validate_latitude(self, value):
        if value is not None and not -90 <= value <= 90:
            raise serializers.ValidationError(
                "Latitude must be between -90 and 90."
            )
        return value

    def validate_longitude(self, value):
        if value is not None and not -180 <= value <= 180:
            raise serializers.ValidationError(
                "Longitude must be between -180 and 180."
            )
        return value

    def validate(self, attrs):
        latitude = attrs.get(
            "latitude",
            getattr(self.instance, "latitude", None)
        )
        longitude = attrs.get(
            "longitude",
            getattr(self.instance, "longitude", None)
        )

        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                "Provide both latitude and longitude, or neither."
            )

        return attrs


class GroupHikeSerializer(serializers.ModelSerializer):
    trail_name = serializers.CharField(
        source="trail.name",
        read_only=True
    )
    spots_left = serializers.IntegerField(read_only=True)

    class Meta:
        model = GroupHike
        fields = [
            "id", "trail", "trail_name", "title",
            "organizer_name", "date", "meeting_time",
            "max_spots", "spots_left", "description"
        ]

    def validate_trail(self, trail):
        if trail.latitude is None or trail.longitude is None:
            raise serializers.ValidationError(
                "Choose a trail with map coordinates."
            )
        return trail

    def validate_date(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError(
                "The hike date cannot be in the past."
            )
        return value

    def validate_max_spots(self, value):
        if value < 2 or value > 12:
            raise serializers.ValidationError(
                "Maximum spots must be between 2 and 12."
            )

        if self.instance:
            registered = self.instance.participants.count()
            if value < registered:
                raise serializers.ValidationError(
                    "Cannot set capacity below registered participants."
                )

        return value


class ParticipantPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = HikeParticipant
        fields = ["id", "nickname"]


class ParticipantRegistrationSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(write_only=True)

    class Meta:
        model = HikeParticipant
        fields = ["id", "nickname", "email", "show_in_list"]