"""Transactional safety messages. Development uses Django's console backend."""
import json
import logging
from urllib.request import Request, urlopen
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from .models import SafetyPlan

logger = logging.getLogger(__name__)


def delivery_mode():
    if settings.BREVO_API_KEY:
        return "live"
    if settings.EMAIL_BACKEND.endswith(".console.EmailBackend"):
        return "simulated" if settings.DEBUG else "disabled"
    if settings.EMAIL_BACKEND.endswith(".smtp.EmailBackend"):
        return "live" if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD else "disabled"
    if settings.EMAIL_BACKEND.endswith(".locmem.EmailBackend"):
        return "simulated"
    return "disabled"


def deliver(subject, message, recipient):
    if not recipient or delivery_mode() == "disabled":
        return False
    try:
        if settings.BREVO_API_KEY:
            payload = {"sender": {"name": "HerTrail", "email": settings.DEFAULT_FROM_EMAIL},
                       "to": [{"email": recipient}], "subject": subject, "textContent": message}
            req = Request("https://api.brevo.com/v3/smtp/email", data=json.dumps(payload).encode(),
                          headers={"api-key": settings.BREVO_API_KEY, "Content-Type": "application/json",
                                   "Accept": "application/json"}, method="POST")
            with urlopen(req, timeout=10) as response:
                return 200 <= response.status < 300
        return send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [recipient]) == 1
    except Exception:
        # Do not log addresses, coordinates or credentials.
        logger.warning("Safety email delivery failed.")
        return False


def local_time(value):
    return timezone.localtime(value).strftime("%d %b %Y, %H:%M %Z")


def description(plan):
    return (f"Hike: {plan.trail.name}\nExpected return: {local_time(plan.expected_return)}\n"
            f"Check-in grace period: until {local_time(plan.check_in_deadline)}\n"
            f"Open HerTrail: {settings.FRONTEND_URL}/safety\n")


def location_text(plan):
    if plan.last_location_at is None or not plan.location_sharing:
        return "No location shared with HerTrail."
    return (f"Last uploaded location (not live): {plan.last_latitude}, {plan.last_longitude}\n"
            f"Recorded: {local_time(plan.last_location_at)}\n"
            f"Reported accuracy: {plan.last_accuracy_m if plan.last_accuracy_m is not None else 'unknown'} m")


def notify_plan_created(plan):
    if plan.owner and deliver("HerTrail: safety plan created",
                              description(plan) + "\nCheck in when you return safely.",
                              plan.owner.email):
        SafetyPlan.objects.filter(pk=plan.pk).update(confirmation_sent_at=timezone.now())
        plan.refresh_from_db()


def notify_plan_completed(plan):
    if plan.owner:
        deliver("HerTrail: safe return confirmed",
                description(plan) + f"Checked in at {local_time(plan.completed_at)}.", plan.owner.email)
    if plan.trusted_contact_email and plan.overdue_notification_at:
        deliver("HerTrail: overdue alert resolved",
                f"{plan.nickname} confirmed their return at {local_time(plan.completed_at)}.",
                plan.trusted_contact_email)


def check_due_plans():
    """Run repeatedly; mark successful notifications once and retry failures.
    Row locks prevent concurrent scheduler requests from sending duplicate alerts.
    """
    now = timezone.now()
    ids = list(SafetyPlan.objects.filter(owner__isnull=False, completed_at__isnull=True,
                                        expected_return__lte=now).values_list("pk", flat=True))
    counts = {"reminders": 0, "overdue": 0, "failed": 0}
    for pk in ids:
        with transaction.atomic():
            plan = SafetyPlan.objects.select_for_update(of=("self",)).select_related("trail", "owner").filter(pk=pk).first()
            if not plan or plan.completed_at or not plan.owner:
                continue
            if plan.check_in_deadline <= now and not plan.overdue_notification_at:
                contact = plan.trusted_contact_email or plan.owner.email
                body = (f"{plan.nickname} has not confirmed returning from a planned hike.\n" +
                        description(plan) + location_text(plan) +
                        "\nThis is an automated overdue notification, not proof of an emergency. "
                        "Try to contact the hiker; if you believe they are in immediate danger, contact local emergency services.")
                if deliver("HerTrail: missed safe-return check-in", body, contact):
                    plan.overdue_notification_at = now
                    plan.save(update_fields=["overdue_notification_at"])
                    counts["overdue"] += 1
                else:
                    counts["failed"] += 1
            elif plan.expected_return <= now < plan.check_in_deadline and not plan.return_reminder_at:
                if deliver("HerTrail: time to check in", description(plan) +
                           "\nPlease confirm your safe return or adjust the plan.",
                           plan.owner.email):
                    plan.return_reminder_at = now
                    plan.save(update_fields=["return_reminder_at"])
                    counts["reminders"] += 1
                else:
                    counts["failed"] += 1
    return counts
