from rest_framework import serializers
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from .models import (
    Trail, GroupHike, HikeParticipant, UserProfile, SafetyPlan, BuddyWatch
)

User = get_user_model()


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
    created_by = serializers.PrimaryKeyRelatedField(
    read_only=True
    )
    

    class Meta:
        model = GroupHike
        fields = [
            "id", "trail", "trail_name", "title",
            "organizer_name", "date", "meeting_time",
            "max_spots", "spots_left", "description", "created_by",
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

class SignupSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password,
            **validated_data
        )

        UserProfile.objects.get_or_create(user=user)
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["username", "email"]


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError(
                "Current password is incorrect."
            )
        return value

    def validate_new_password(self, value):
        validate_password(
            value,
            user=self.context["request"].user
        )
        return value


class HikeParticipantSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(write_only=True)

    class Meta:
        model = HikeParticipant
        fields = [
            "id", "hike", "user", "nickname",
            "email", "show_in_list"
        ]
        read_only_fields = ["id", "user"]

    def validate_hike(self, hike):
        if self.instance and hike.pk != self.instance.hike_id:
            raise serializers.ValidationError(
                "You cannot move a registration to another hike."
            )

        if hike.date < timezone.localdate():
            raise serializers.ValidationError(
                "The hike has already passed."
            )
        return hike


class SafetyPlanSerializer(serializers.ModelSerializer):
    status = serializers.CharField(read_only=True)
    check_in_deadline = serializers.DateTimeField(
        read_only=True
    )

    class Meta:
        model = SafetyPlan
        fields = [
            "id", "owner", "trail", "nickname",
            "expected_return", "created_at",
            "completed_at", "token",
            "status", "check_in_deadline"
        ]
        read_only_fields = [
            "id", "owner", "created_at", "token"
        ]

    def validate_expected_return(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError(
                "Return time must be in the future."
            )
        return value


class BuddyWatchSerializer(serializers.ModelSerializer):
    status = serializers.CharField(
        source="plan.status",
        read_only=True
    )

    class Meta:
        model = BuddyWatch
        fields = ["id", "plan", "token", "status"]
        read_only_fields = ["id", "token"]

    def validate_plan(self, plan):
        user = self.context["request"].user

        if plan.owner_id != user.id:
            raise serializers.ValidationError(
                "This safety plan does not belong to you."
            )

        existing = BuddyWatch.objects.filter(plan=plan)

        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise serializers.ValidationError(
                "This plan already has a Buddy Watch."
            )

        return plan