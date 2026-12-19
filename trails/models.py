from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid
from datetime import timedelta
from django.utils import timezone
from django.conf import settings

class Trail(models.Model):
    name = models.CharField(max_length=100)
    location = models.CharField(max_length=100)
    difficulty = models.CharField(max_length=20)

    distance_km = models.FloatField()
    duration_minutes = models.PositiveIntegerField()

    description = models.TextField()

    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    def __str__(self):
        return self.name

class GroupHike(models.Model):
    trail = models.ForeignKey(
        Trail,
        on_delete=models.PROTECT
    )

    title = models.CharField(max_length=100)
    organizer_name = models.CharField(max_length=40)
    date = models.DateField()
    meeting_time = models.TimeField()
    description = models.TextField(blank=True)

    max_spots = models.PositiveSmallIntegerField(
        default=6,
        validators=[
            MinValueValidator(2),
            MaxValueValidator(12)
        ]
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_group_hikes"
    )


    @property
    def spots_left(self):
        return self.max_spots - self.participants.count()
    
    @property
    def visible_participants(self):
        return self.participants.filter(
            show_in_list=True
    ).order_by("id")

    def __str__(self):
        return self.title


class HikeParticipant(models.Model):
    hike = models.ForeignKey(
        GroupHike,
        on_delete=models.CASCADE,
        related_name="participants"
    )

    nickname = models.CharField(max_length=40)
    email = models.EmailField(blank=True)
    show_in_list = models.BooleanField(default=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="hike_registrations"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["hike", "nickname"],
                name="unique_nickname_per_hike"
            )
        ]

    def __str__(self):
        return self.nickname

class SafetyPlan(models.Model):
    trail = models.ForeignKey(
        Trail,
        on_delete=models.PROTECT
    )

    nickname = models.CharField(max_length=40)

    expected_return = models.DateTimeField()

    created_at = models.DateTimeField(auto_now_add=True)

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="safety_plans"
    )

    trusted_contact_email = models.EmailField(blank=True)
    location_sharing = models.BooleanField(default=False)
    last_latitude = models.FloatField(null=True, blank=True)
    last_longitude = models.FloatField(null=True, blank=True)
    last_accuracy_m = models.FloatField(null=True, blank=True)
    last_location_at = models.DateTimeField(null=True, blank=True)
    confirmation_sent_at = models.DateTimeField(null=True, blank=True)
    return_reminder_at = models.DateTimeField(null=True, blank=True)
    overdue_notification_at = models.DateTimeField(null=True, blank=True)

    @property
    def check_in_deadline(self):
        return self.expected_return + timedelta(minutes=15)

    @property
    def status(self):
        if self.completed_at is not None:
            return "completed"

        if timezone.now() > self.check_in_deadline:
            return "overdue"

        return "active"

    def __str__(self):
        return f"{self.nickname} - {self.trail.name}"

class BuddyWatch(models.Model):
    plan = models.OneToOneField(
        SafetyPlan,
        on_delete=models.CASCADE,
        related_name="buddy_watch"
    )

    token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    def __str__(self):
        return f"Buddy watch for {self.plan.nickname}"
    
class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hertrail_profile"
    )

    favorite_trails = models.ManyToManyField(
        Trail,
        blank=True,
        related_name="favorited_by_profiles"
    )

    def __str__(self):
        return f"Profile of {self.user.username}"