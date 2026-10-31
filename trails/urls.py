from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),

    path('map/', views.map_page, name='map_page'),

    path('api/trails/', views.trail_list, name='trail_list'),

    path('api/trails/<int:trail_id>/', views.trail_detail, name='trail_detail'),

    path('community/', views.community, name='community'),

    path('community/join/<int:hike_id>/', views.join_hike, name='join_hike'),

    path('safety/', views.safety, name='safety'),
    
    path(
    'safety/<uuid:token>/',
    views.safety_detail,
    name='safety_detail' ),
    
    path(
    'safety/<uuid:token>/complete/',
    views.safety_complete,
    name='safety_complete' ),

    path(
    'safety/buddy/<uuid:token>/',
    views.buddy_watch,
    name='buddy_watch'), 
    path(
    'safety/buddy/<uuid:token>/status/',
    views.buddy_status,
    name='buddy_status' ),
]