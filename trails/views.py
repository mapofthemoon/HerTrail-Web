import json
import logging

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import (
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import (
    render,
    redirect,
    get_object_or_404,
)
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import (
    Trail,
    GroupHike,
    HikeParticipant,
    SafetyPlan,
    BuddyWatch,
)

from .forms import (
    GroupHikeForm,
    JoinHikeForm,
    SafetyPlanForm,
)


logger = logging.getLogger(__name__)


TRAIL_FIELDS = [
    "name",
    "location",
    "difficulty",
    "distance_km",
    "duration_minutes",
    "description",
    "latitude",
    "longitude",
]

REQUIRED_FIELDS = TRAIL_FIELDS[:6]


# =========================================================
# HOME
# =========================================================

def home(request):
    trails = Trail.objects.filter(
        latitude__isnull=False,
        longitude__isnull=False
    ).order_by("id")[:3]

    return render(request, "trails/home.html", {
        "trails": trails
    })


# =========================================================
# MAP
# =========================================================

def map_page(request):
    return render(request, "trails/map.html")


# =========================================================
# ORIGINAL TRAIL API HELPERS
# =========================================================

def trail_to_dict(trail):
    return {
        "id": trail.id,
        "name": trail.name,
        "location": trail.location,
        "difficulty": trail.difficulty,
        "distance_km": trail.distance_km,
        "duration_minutes": trail.duration_minutes,
        "description": trail.description,
        "latitude": trail.latitude,
        "longitude": trail.longitude,
    }


def read_trail_data(request):
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None, "Please send valid JSON."

    if not isinstance(data, dict):
        return None, "JSON must contain an object."

    for field in REQUIRED_FIELDS:
        if field not in data:
            return None, f"Missing field: {field}"

    return data, None


def save_trail(trail, data):
    for field in TRAIL_FIELDS:
        setattr(trail, field, data.get(field))

    try:
        trail.full_clean()
    except ValidationError as error:
        return error.message_dict

    trail.save()
    return None


# =========================================================
# ORIGINAL TRAIL CRUD API
# Legacy views: keep their URL routes disabled.
# Use the protected /api/v2/trails/ API instead.
# =========================================================

@csrf_exempt
def trail_list(request):

    if request.method == "GET":
        trails = Trail.objects.all()

        result = [
            trail_to_dict(trail)
            for trail in trails
        ]

        return JsonResponse({"trails": result})

    elif request.method == "POST":
        data, error = read_trail_data(request)

        if error:
            return JsonResponse(
                {"error": error},
                status=400
            )

        trail = Trail()
        errors = save_trail(trail, data)

        if errors:
            return JsonResponse(
                {"errors": errors},
                status=400
            )

        return JsonResponse(
            trail_to_dict(trail),
            status=201
        )

    return JsonResponse(
        {"error": "Method not allowed"},
        status=405
    )


@csrf_exempt
def trail_detail(request, trail_id):

    trail = Trail.objects.filter(id=trail_id).first()

    if trail is None:
        return JsonResponse(
            {"error": "Trail not found"},
            status=404
        )

    if request.method == "GET":
        return JsonResponse(trail_to_dict(trail))

    elif request.method == "PUT":
        data, error = read_trail_data(request)

        if error:
            return JsonResponse(
                {"error": error},
                status=400
            )

        errors = save_trail(trail, data)

        if errors:
            return JsonResponse(
                {"errors": errors},
                status=400
            )

        return JsonResponse(trail_to_dict(trail))

    elif request.method == "DELETE":
        try:
            trail.delete()
        except ProtectedError:
            return JsonResponse(
                {
                    "error": (
                        "This trail is used by a group hike "
                        "or safety plan and cannot be deleted."
                    )
                },
                status=409
            )

        return JsonResponse({
            "message": "Trail deleted successfully"
        })

    return JsonResponse(
        {"error": "Method not allowed"},
        status=405
    )


# =========================================================
# COMMUNITY
# =========================================================

def community(request):

    # Only authenticated users can create group hikes.
    if request.method == "POST" and not request.user.is_authenticated:
        return HttpResponseForbidden(
            "Please use the authenticated HerTrail portal."
        )

    if request.method == "POST":
        form = GroupHikeForm(request.POST)

        if form.is_valid():
            hike = form.save(commit=False)
            hike.created_by = request.user
            hike.save()

            messages.success(
                request,
                "Your group hike was created!"
            )

            return redirect("community")

    else:
        form = GroupHikeForm()

    hikes = GroupHike.objects.filter(
        date__gte=timezone.localdate()
    ).select_related("trail").order_by(
        "date", "meeting_time"
    )

    return render(request, "trails/community.html", {
        "form": form,
        "hikes": hikes
    })


# =========================================================
# JOIN A GROUP HIKE
# =========================================================

@require_POST
def join_hike(request, hike_id):

    # Authentication is required to join.
    if not request.user.is_authenticated:
        return HttpResponseForbidden(
            "Please use the authenticated HerTrail portal."
        )

    form = JoinHikeForm(request.POST)

    feedback_url = reverse("community") + "#join-feedback"

    if not form.is_valid():
        messages.error(
            request,
            "Please enter a valid nickname and email."
        )
        return redirect(feedback_url)

    nickname = form.cleaned_data["nickname"]
    email = form.cleaned_data["email"]
    show_in_list = form.cleaned_data["show_in_list"]

    # Prevent concurrent registrations from overfilling the hike.
    with transaction.atomic():

        hike = get_object_or_404(
            GroupHike.objects.select_for_update(),
            id=hike_id
        )

        if hike.date < timezone.localdate():
            messages.error(
                request,
                "This hike has passed."
            )
            return redirect(feedback_url)

        if hike.participants.filter(
            user=request.user
        ).exists():
            messages.error(
                request,
                "You have already joined this hike."
            )
            return redirect(feedback_url)

        if hike.participants.filter(
            nickname__iexact=nickname
        ).exists():
            messages.error(
                request,
                "This nickname is already registered."
            )
            return redirect(feedback_url)

        if hike.spots_left <= 0:
            messages.error(
                request,
                "Sorry, this hike is full!"
            )
            return redirect(feedback_url)

        HikeParticipant.objects.create(
            hike=hike,
            user=request.user,
            nickname=nickname,
            email=email,
            show_in_list=show_in_list
        )

    # Send confirmation email after registration.
    email_message = (
        f"Hi {nickname}!\n\n"
        f"You're registered for {hike.title}!\n\n"
        f"Trail: {hike.trail.name}\n"
        f"Date: {hike.date:%d %B %Y}\n"
        f"Meeting time: {hike.meeting_time:%H:%M}\n"
        f"Organizer: {hike.organizer_name}\n\n"
        "Have a lovely hike!\n"
        "HerTrail ♡"
    )

    try:
        sent = send_mail(
            subject="You're going hiking! ♡ | HerTrail",
            message=email_message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False
        )

        if sent == 1:
            messages.success(
                request,
                f"You're in, {nickname}! ♡ "
                "Confirmation email submitted. "
                "Check your inbox."
            )
        else:
            messages.warning(
                request,
                "You joined successfully, but the email "
                "could not be submitted."
            )

    except Exception:
        logger.exception("Hike confirmation email failed")

        messages.warning(
            request,
            "You joined successfully, but "
            "email sending failed."
        )

    return redirect(feedback_url)


# =========================================================
# SAFETY PLAN
# =========================================================

def safety(request):

    # Only authenticated users can create safety plans.
    if request.method == "POST" and not request.user.is_authenticated:
        return HttpResponseForbidden(
            "Please use the authenticated HerTrail portal."
        )

    if request.method == "POST":
        form = SafetyPlanForm(request.POST)

        if form.is_valid():
            plan = form.save(commit=False)

            # Assign ownership to the logged-in user.
            plan.owner = request.user
            plan.save()

            return redirect(
                "safety_detail",
                token=plan.token
            )

    else:
        form = SafetyPlanForm()

    return render(request, "trails/safety.html", {
        "form": form
    })


# =========================================================
# SAFETY PLAN DETAILS
# =========================================================

def safety_detail(request, token):

    # A private owner view must require authentication.
    if not request.user.is_authenticated:
        return HttpResponseForbidden(
            "Please log in to view this safety plan."
        )

    plan = get_object_or_404(
        SafetyPlan,
        token=token
    )

    if (
        plan.owner_id != request.user.id
        and not request.user.is_staff
    ):
        return HttpResponseForbidden(
            "You cannot view another user's safety plan."
        )

    watch, created = BuddyWatch.objects.get_or_create(
        plan=plan
    )

    buddy_link = request.build_absolute_uri(
        reverse("buddy_watch", args=[watch.token])
    )

    return render(request, "trails/safety_detail.html", {
        "plan": plan,
        "buddy_link": buddy_link
    })


# =========================================================
# COMPLETE SAFETY PLAN
# =========================================================

@require_POST
def safety_complete(request, token):

    if not request.user.is_authenticated:
        return HttpResponseForbidden(
            "Please use the authenticated HerTrail portal."
        )

    plan = get_object_or_404(
        SafetyPlan,
        token=token
    )

    # Prevent users from modifying other users' plans.
    if (
        plan.owner_id != request.user.id
        and not request.user.is_staff
    ):
        return HttpResponseForbidden(
            "You cannot complete another user's plan."
        )

    if plan.completed_at is None:
        plan.completed_at = timezone.now()
        plan.save(update_fields=["completed_at"])

    return redirect(
        "safety_detail",
        token=plan.token
    )


# =========================================================
# BUDDY WATCH
# =========================================================

def buddy_watch(request, token):

    watch = get_object_or_404(
        BuddyWatch.objects.select_related(
            "plan__trail"
        ),
        token=token
    )

    return render(request, "trails/buddy_watch.html", {
        "plan": watch.plan,
        "watch_token": watch.token
    })


# =========================================================
# BUDDY WATCH STATUS
# =========================================================

def buddy_status(request, token):

    watch = get_object_or_404(
        BuddyWatch.objects.select_related("plan"),
        token=token
    )

    response = JsonResponse({
        "status": watch.plan.status
    })

    response["Cache-Control"] = "no-store"

    return response