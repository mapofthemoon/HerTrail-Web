from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from django.db import transaction
from rest_framework import serializers

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    OutstandingToken,
    BlacklistedToken,
)

from .models import Trail, UserProfile
from .serializers import (
    SignupSerializer,
    UserUpdateSerializer,
    PasswordChangeSerializer,
    TrailSerializer,
)

User = get_user_model()


def user_data(user):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
    }


@api_view(["POST"])
@permission_classes([AllowAny])
def signup(request):
    serializer = SignupSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = serializer.save()

    return Response(
        user_data(user),
        status=status.HTTP_201_CREATED
    )


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def me(request):
    user = request.user

    if request.method == "GET":
        UserProfile.objects.get_or_create(user=user)
        return Response(user_data(user))

    if request.method == "PATCH":
        serializer = UserUpdateSerializer(
            user,
            data=request.data,
            partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(user_data(user))

    with transaction.atomic():
        # Remove private safety and participation records; do not leave orphaned location/contact data.
        user.safety_plans.all().delete()
        user.hike_registrations.all().delete()
        user.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    serializer = PasswordChangeSerializer(
        data=request.data,
        context={"request": request}
    )
    serializer.is_valid(raise_exception=True)

    user = request.user
    user.set_password(
        serializer.validated_data["new_password"]
    )
    user.save(update_fields=["password"])

    # Revoke the user's refresh tokens.
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)

    return Response({
        "message": "Password changed. Please log in again."
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    refresh = request.data.get("refresh")

    if not refresh:
        return Response(
            {"error": "Refresh token is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        token = RefreshToken(refresh)

        if str(token["user_id"]) != str(request.user.pk):
            return Response(
                {"error": "Token does not belong to you."},
                status=status.HTTP_403_FORBIDDEN
            )

        token.blacklist()

    except (TokenError, KeyError):
        return Response(
            {"error": "Invalid or expired refresh token."},
            status=status.HTTP_400_BAD_REQUEST
        )

    return Response({"message": "Logged out."})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def favorites(request):
    profile, _ = UserProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == "GET":
        trails = profile.favorite_trails.all().order_by("id")
        return Response(
            TrailSerializer(trails, many=True).data
        )

    trail_id = request.data.get("trail_id")
    if not trail_id:
        return Response(
            {"error": "trail_id is required."},
            status=status.HTTP_400_BAD_REQUEST
        )

    trail_id = serializers.IntegerField(min_value=1).run_validation(trail_id)
    trail = get_object_or_404(Trail, pk=trail_id)
    profile.favorite_trails.add(trail)

    return Response(
        {"message": "Trail added to favorites."},
        status=status.HTTP_201_CREATED
    )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def remove_favorite(request, trail_id):
    profile, _ = UserProfile.objects.get_or_create(
        user=request.user
    )

    trail = get_object_or_404(
        profile.favorite_trails.all(),
        pk=trail_id
    )

    profile.favorite_trails.remove(trail)

    return Response(status=status.HTTP_204_NO_CONTENT)