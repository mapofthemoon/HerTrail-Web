"""Validated query-parameter browsing for public trail and hike lists."""
from rest_framework import serializers
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
from .models import Trail


class BrowsePagination(PageNumberPagination):
    page_size = 6
    page_size_query_param = "page_size"
    max_page_size = 100


class TrailQuery(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    difficulty = serializers.CharField(required=False, max_length=20)
    location = serializers.CharField(required=False, max_length=100)
    max_distance = serializers.FloatField(required=False, min_value=0)
    ordering = serializers.ChoiceField(required=False, choices=[
        "name", "-name", "distance_km", "-distance_km",
        "duration_minutes", "-duration_minutes", "id", "-id",
    ])
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100)


class HikeQuery(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    trail = serializers.IntegerField(required=False, min_value=1)
    ordering = serializers.ChoiceField(required=False, choices=[
        "date", "-date", "title", "-title", "id", "-id",
    ])
    mine = serializers.BooleanField(required=False)
    upcoming = serializers.BooleanField(required=False)
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100)


def validated(query, serializer_class):
    parser = serializer_class(data=query.dict())
    parser.is_valid(raise_exception=True)
    return parser.validated_data


def trails_matching(qs, params):
    search = params.get("search")
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(location__icontains=search) |
                       Q(description__icontains=search))
    if "difficulty" in params:
        qs = qs.filter(difficulty__iexact=params["difficulty"])
    if "location" in params:
        qs = qs.filter(location__icontains=params["location"])
    if "max_distance" in params:
        qs = qs.filter(distance_km__lte=params["max_distance"])
    return qs.order_by(params.get("ordering", "id"), "id")
