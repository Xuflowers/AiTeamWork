"""review URL —— M4 复习模式

**每条 pattern 同时注册带斜杠与不带斜杠两份。**

原因见 issue #63：Django 的 APPEND_SLASH 只在请求路径不以 `/` 结尾时补斜杠，
GET 能靠 301 重定向兜回，但 **POST 在重定向前就抛 RuntimeError → 500**
（"can't redirect to the slash URL while maintaining POST data"）。
SPEC §4.2 的接口表写的是不带斜杠的路径，任何人照文档调 POST 都会 500。

两份都注册后：前端带不带斜杠都能通，且与 `poems/urls.py` 的既有做法一致。
命名约定：带斜杠的原名不动，新增的加 `-noslash` 后缀（与 poems/ 的 `-slash` 对称）。
"""
from django.urls import path
from . import views

urlpatterns = [
    path('review/', views.review_list, name='review-list'),
    path('review', views.review_list, name='review-list-noslash'),
    path('review/init/', views.review_init, name='review-init'),
    path('review/init', views.review_init, name='review-init-noslash'),
    path('review/record/', views.review_record, name='review-record'),
    path('review/record', views.review_record, name='review-record-noslash'),
    path('review/stats/', views.review_stats, name='review-stats'),
    path('review/stats', views.review_stats, name='review-stats-noslash'),
]
