"""poets URL —— M6 诗人生平时间线（全部公开）"""
from django.urls import path
from . import views

urlpatterns = [
    path('poets/', views.poet_list, name='poet-list'),
    path('poets/<int:pk>/', views.poet_timeline, name='poet-timeline'),
    path('poets/<int:poet_id>/events/', views.poet_event_list, name='poet-events'),
]
