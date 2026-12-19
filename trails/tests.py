from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from .models import Trail, GroupHike, SafetyPlan, BuddyWatch
from .notifications import check_due_plans

User = get_user_model()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   BREVO_API_KEY="", SAFETY_CRON_SECRET="test-only-cron-secret")
class HerTrailTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user("alice", email="alice@example.test", password="test-account-1!")
        self.other = User.objects.create_user("beth", email="beth@example.test", password="test-account-2!")
        self.trail = Trail.objects.create(name="A Mountain Trail", location="Almaty", difficulty="easy",
                                         distance_km=5, duration_minutes=80, description="A test trail",
                                         latitude=43.16, longitude=77.06)
        self.future = timezone.now() + timedelta(hours=5)

    def login_as(self, user=None):
        self.client.force_authenticate(user=user or self.owner)

    def plan(self, **kwargs):
        defaults = dict(owner=self.owner, trail=self.trail, nickname="Alice",
                        expected_return=self.future, trusted_contact_email="buddy@example.test",
                        location_sharing=True)
        defaults.update(kwargs)
        return SafetyPlan.objects.create(**defaults)

    def test_signup_login_refresh_logout(self):
        r = self.client.post("/api/auth/signup/", {"username": "newhiker", "email": "new@example.test",
                                                    "password": "random-test-user-123!"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(mail.outbox), 0)  # No registration email.
        r = self.client.post("/api/auth/login/", {"username": "newhiker", "password": "random-test-user-123!"})
        self.assertEqual(r.status_code, 200)
        tokens = r.json()
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": tokens["refresh"]}).status_code, 200)
        self.client.credentials()
        self.assertEqual(self.client.post("/api/auth/token/refresh/", {"refresh": tokens["refresh"]}).status_code, 401)

    def test_query_browsing(self):
        for i in range(4):
            Trail.objects.create(name=f"Easy {i}", location="Almaty", difficulty="easy", distance_km=i+1,
                                 duration_minutes=30, description="Test")
        Trail.objects.create(name="Hard trail", location="Other", difficulty="hard", distance_km=9,
                             duration_minutes=60, description="Test")
        r = self.client.get("/api/v2/trails/", {"search": "Almaty", "difficulty": "easy",
                            "ordering": "-distance_km", "page_size": 2, "page": 1})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 5)
        self.assertEqual([t["distance_km"] for t in r.data["results"]], [5, 4])
        self.assertIsNotNone(r.data["next"])
        r = self.client.get("/api/v2/trails/", {"search": "Almaty", "difficulty": "easy",
                            "ordering": "-distance_km", "page_size": 2, "page": 2})
        self.assertEqual([t["distance_km"] for t in r.data["results"]], [3, 2])
        self.assertEqual(self.client.get("/api/v2/trails/?ordering=bad").status_code, 400)
        self.assertEqual(self.client.get("/api/v2/trails/?max_distance=-9").status_code, 400)
        self.assertEqual(self.client.get("/api/v2/trails/?page_size=120").status_code, 400)
        self.assertEqual(self.client.get("/api/v2/trails/?search=zzzz").data["count"], 0)

    def test_guest_protected_endpoints_and_hike_ownership(self):
        self.assertEqual(self.client.get("/api/v2/trails/").status_code, 200)
        self.assertEqual(self.client.post("/api/v2/trails/", {}).status_code, 401)
        self.assertEqual(self.client.get("/api/v2/safety-plans/").status_code, 401)
        self.assertEqual(self.client.get("/api/v2/hikes/?mine=true").status_code, 401)
        self.login_as()
        r = self.client.post("/api/v2/hikes/", {
            "trail": self.trail.pk, "title": "Weekend", "organizer_name": "Alice",
            "date": (timezone.localdate()+timedelta(days=1)).isoformat(), "meeting_time": "09:00",
            "max_spots": 2, "description": "test"
        })
        self.assertEqual(r.status_code, 201, r.data)
        url = f"/api/v2/hikes/{r.data['id']}/"
        self.assertEqual(self.client.get("/api/v2/hikes/?mine=true").data["count"], 1)
        self.login_as(self.other)
        self.assertEqual(self.client.get("/api/v2/hikes/?mine=true").data["count"], 0)
        self.assertEqual(self.client.patch(url, {"title": "not mine"}).status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)
        reg = self.client.post(url+"participants/", {"nickname": "Beth", "email": "beth@example.test",
                                                    "show_in_list": True})
        self.assertEqual(reg.status_code, 201)
        self.assertEqual(self.client.get(url+"availability/").data["spots_left"], 1)
        self.assertEqual(self.client.post(url+"participants/", {"nickname": "Beth2", "email": "beth@example.test"}).status_code, 400)
        self.assertNotIn("email", self.client.get(url+"participants/").data[0])
        self.assertEqual(self.client.delete(f"/api/v2/registrations/{reg.data['id']}/").status_code, 204)

    def test_create_plan_confirmation_owner_private_buddy(self):
        self.login_as()
        r = self.client.post("/api/v2/safety-plans/", {"trail": self.trail.pk, "nickname": "Alice",
                             "expected_return": self.future.isoformat(), "trusted_contact_email": "buddy@example.test",
                             "location_sharing": True})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["alice@example.test"])
        self.assertIsNotNone(r.data["confirmation_sent_at"])
        token = r.data["buddy_token"]
        self.assertTrue(token)
        pk = r.data["id"]
        self.login_as(self.other)
        self.assertEqual(self.client.get("/api/v2/safety-plans/").data, [])
        self.assertEqual(self.client.get(f"/api/v2/safety-plans/{pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/v2/safety-plans/{pk}/check_in/").status_code, 404)
        self.client.force_authenticate(user=None)
        r = self.client.get(f"/api/safety/buddy/{token}/")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("trusted_contact_email", r.data)
        self.assertNotIn("last_latitude", r.data)

    def test_location_opt_in_validation_and_safe_return(self):
        self.login_as()
        p = self.plan(location_sharing=False)
        url = f"/api/v2/safety-plans/{p.pk}/"
        point = {"latitude": 43.2, "longitude": 77.1, "accuracy_m": 8, "recorded_at": timezone.now().isoformat()}
        self.assertEqual(self.client.post(url+"location/", point).status_code, 400)
        self.assertEqual(self.client.patch(url, {"location_sharing": True}).status_code, 200)
        self.assertEqual(self.client.post(url+"location/", {**point, "latitude": 123}).status_code, 400)
        self.assertEqual(self.client.post(url+"location/", point).status_code, 200)
        stale = {**point, "latitude": 40, "recorded_at": (timezone.now()-timedelta(hours=1)).isoformat()}
        self.assertEqual(self.client.post(url+"location/", stale).data["last_latitude"], 43.2)
        self.assertEqual(self.client.post(url+"check_in/").data["status"], "completed")
        p.refresh_from_db()
        self.assertFalse(p.location_sharing)
        self.assertIsNone(p.last_latitude)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client.post(url+"check_in/").status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client.post(url+"location/", point).status_code, 400)

    def test_due_reminder_and_overdue_alert_only_once(self):
        p = self.plan(expected_return=timezone.now()-timedelta(minutes=2))
        self.assertEqual(check_due_plans()["reminders"], 1)
        self.assertEqual(check_due_plans()["reminders"], 0)
        self.assertEqual(mail.outbox[0].to, ["alice@example.test"])
        p.expected_return = timezone.now()-timedelta(minutes=20)
        p.last_latitude, p.last_longitude = 43.12, 77.12
        p.last_location_at = timezone.now()-timedelta(minutes=30)
        p.save()
        self.assertEqual(check_due_plans()["overdue"], 1)
        self.assertEqual(check_due_plans()["overdue"], 0)
        self.assertEqual(mail.outbox[1].to, ["buddy@example.test"])
        self.assertIn("43.12, 77.12", mail.outbox[1].body)
        self.assertIn("not live", mail.outbox[1].body)
        self.login_as()
        self.assertEqual(self.client.post(f"/api/v2/safety-plans/{p.id}/check_in/").status_code, 200)
        self.assertEqual(mail.outbox[-1].to, ["buddy@example.test"])

    def test_due_retry_and_cron_permission(self):
        p = self.plan(expected_return=timezone.now()-timedelta(minutes=20))
        with patch("trails.notifications.deliver", return_value=False):
            self.assertEqual(check_due_plans()["failed"], 1)
        p.refresh_from_db()
        self.assertIsNone(p.overdue_notification_at)
        self.assertEqual(self.client.post("/api/safety/check-due/").status_code, 403)
        self.assertEqual(self.client.post("/api/safety/check-due/", HTTP_AUTHORIZATION="Bearer test-only-cron-secret").status_code, 200)
        p.refresh_from_db()
        self.assertIsNotNone(p.overdue_notification_at)

    def test_past_plan_rejected_and_completed_plan_no_update(self):
        self.login_as()
        r = self.client.post("/api/v2/safety-plans/", {"trail": self.trail.pk, "nickname": "Alice",
                             "expected_return": (timezone.now()-timedelta(days=1)).isoformat()})
        self.assertEqual(r.status_code, 400)
        p = self.plan(completed_at=timezone.now())
        self.assertEqual(self.client.patch(f"/api/v2/safety-plans/{p.pk}/", {"nickname": "new"}).status_code, 400)
        self.assertEqual(self.client.patch(f"/api/v2/safety-plans/{p.pk}/", {"location_sharing": False}).status_code, 200)
