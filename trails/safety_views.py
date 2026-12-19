import secrets
from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import BuddyWatch
from .notifications import check_due_plans

@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def check_due(request):
    secret = settings.SAFETY_CRON_SECRET
    expected = "Bearer " + secret
    if not secret or not secrets.compare_digest(request.headers.get("Authorization", ""), expected):
        return Response({"error": "Not authorized."}, status=403)
    result = check_due_plans()
    return Response(result, status=503 if result["failed"] else 200)

@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def buddy_status(request, token):
    watch = get_object_or_404(BuddyWatch.objects.select_related("plan", "plan__trail"), token=token)
    plan = watch.plan
    # A share link intentionally exposes only the status and return time, never email or GPS.
    return Response({"nickname": plan.nickname, "trail_name": plan.trail.name,
                     "expected_return": plan.expected_return, "check_in_deadline": plan.check_in_deadline,
                     "status": plan.status, "completed_at": plan.completed_at},
                    headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
