"""poets URL —— M6 诗人生平时间线（全部公开）

每条 pattern 同时注册带斜杠与不带斜杠两份，原因见 issue #63
（`APPEND_SLASH` 救得了 GET，救不了 POST —— POST 会在重定向前抛 RuntimeError）。
前端 `api/poems.js:fetchPoetOptions` 调的正是不带斜杠的 `/poets`，
此前靠 301 兜回，现在直接命中，少一次往返。
"""
from django.urls import path
from . import views

urlpatterns = [
    path('poets/', views.poet_list, name='poet-list'),
    path('poets', views.poet_list, name='poet-list-noslash'),
    path('poets/<int:pk>/', views.poet_timeline, name='poet-timeline'),
    path('poets/<int:pk>', views.poet_timeline, name='poet-timeline-noslash'),
    path('poets/<int:poet_id>/events/', views.poet_event_list, name='poet-events'),
    path('poets/<int:poet_id>/events', views.poet_event_list, name='poet-events-noslash'),
]
