"""review URL —— M4 复习模式"""
from django.urls import path
from . import views

urlpatterns = [
    path('review/', views.review_list, name='review-list'),
    path('review/init/', views.review_init, name='review-init'),
    path('review/record/', views.review_record, name='review-record'),
    path('review/stats/', views.review_stats, name='review-stats'),
]
