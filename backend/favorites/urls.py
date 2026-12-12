"""favorites URL —— 收藏（需要登录）

每条 pattern 同时注册带斜杠与不带斜杠两份，原因见 issue #63：
`SPEC §4.2` 的 #17/#18 写作 `/api/v1/favorites/{poemId}`（不带斜杠），
但这里原本只注册了带斜杠的写法。`APPEND_SLASH` 对 POST 无效 ——
POST 会在重定向前抛 RuntimeError 返回 500，DELETE 则是 301。
"""
from django.urls import path
from . import views

urlpatterns = [
    path('favorites/', views.list_favorites, name='favorite-list'),
    path('favorites', views.list_favorites, name='favorite-list-noslash'),
    path('favorites/<int:poem_id>/', views.favorite_detail, name='favorite-detail'),
    path('favorites/<int:poem_id>', views.favorite_detail, name='favorite-detail-noslash'),
]
