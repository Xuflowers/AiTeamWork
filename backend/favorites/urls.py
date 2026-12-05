"""favorites URL —— 收藏（需要登录）"""
from django.urls import path
from . import views

urlpatterns = [
    path('favorites/', views.list_favorites, name='favorite-list'),
    path('favorites/<int:poem_id>/', views.favorite_detail, name='favorite-detail'),
]
