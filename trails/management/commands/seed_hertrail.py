from datetime import date, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from trails.models import (
    Trail,
    GroupHike,
    HikeParticipant,
    SafetyPlan,
    BuddyWatch,
    UserProfile,
)

User = get_user_model()


class Command(BaseCommand):
    help = "Create at least 10 demo records per application table"

    def handle(self, *args, **options):
        today = timezone.localdate()

        for i in range(1, 11):
            username = f"hertrail_demo_{i}"

            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": f"demo{i}@example.com",
                }
            )

            if created:
                user.set_password("HerTrailDemo2026!")
                user.save(update_fields=["password"])

            profile, _ = UserProfile.objects.get_or_create(
                user=user
            )

            trail, _ = Trail.objects.get_or_create(
                name=f"Demo Trail {i:02d}",
                defaults={
                    "location": "Almaty",
                    "difficulty": (
                        ["easy", "medium", "hard"][(i - 1) % 3]
                    ),
                    "distance_km": float(3 + i),
                    "duration_minutes": 60 + 15 * i,
                    "description": "Demo hiking location",
                    "latitude": 43.10 + i * 0.01,
                    "longitude": 77.00 + i * 0.01,
                }
            )

            hike, _ = GroupHike.objects.get_or_create(
                title=f"Demo Group Hike {i:02d}",
                defaults={
                    "trail": trail,
                    "created_by": user,
                    "organizer_name": username,
                    "date": today + timedelta(days=30 + i),
                    "meeting_time": time(9, 0),
                    "max_spots": 6,
                    "description": "Demo group hiking event",
                }
            )

            HikeParticipant.objects.get_or_create(
                hike=hike,
                nickname=f"DemoHiker{i:02d}",
                defaults={
                    "user": user,
                    "email": f"demo{i}@example.com",
                    "show_in_list": True,
                }
            )

            plan, _ = SafetyPlan.objects.get_or_create(
                nickname=f"DemoSafety{i:02d}",
                trail=trail,
                defaults={
                    "owner": user,
                    "expected_return": (
                        timezone.now()
                        + timedelta(days=30 + i)
                    ),
                }
            )

            BuddyWatch.objects.get_or_create(plan=plan)

            # Creates a many-to-many junction-table record
            profile.favorite_trails.add(trail)

        through = UserProfile.favorite_trails.through

        counts = {
            "Users": User.objects.count(),
            "UserProfiles": UserProfile.objects.count(),
            "Trails": Trail.objects.count(),
            "GroupHikes": GroupHike.objects.count(),
            "HikeParticipants": HikeParticipant.objects.count(),
            "SafetyPlans": SafetyPlan.objects.count(),
            "BuddyWatches": BuddyWatch.objects.count(),
            "Favorite links (M2M)": through.objects.count(),
        }

        for name, count in counts.items():
            self.stdout.write(f"{name}: {count}")

        if any(count < 10 for count in counts.values()):
            raise RuntimeError(
                "Some application tables have fewer than 10 rows."
            )

        self.stdout.write(
            self.style.SUCCESS("Demo data ready!")
        )