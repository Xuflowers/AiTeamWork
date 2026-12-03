"""poets URL —— M6 诗人生平时间线"""
from django.urls import path
from .views import (
    PoetListView,
    PoetTimelineView,
    PoetEventListView,
)

urlpatterns = [
    path('poets/', PoetListView.as_view(), name='poet-list'),
    path('poets/<int:pk>/', PoetTimelineView.as_view(), name='poet-timeline'),
    path('poets/<int:poet_id>/events/', PoetEventListView.as_view(), name='poet-events'),
]
