"""challenge app 路由 — M3 闯关模式（SPEC §4.2 接口 #9–12）

挂载于项目根 urls.py 的 ``/api/v1/`` 前缀下。
路径不带尾斜杠，与 SPEC §4.2 及 M1 的写法保持一致。
"""
from django.urls import path

from .views import challenge_detail, challenge_records, challenge_submit, level_list

urlpatterns = [
    path('levels', level_list, name='challenge-level-list'),
    # records 必须排在 <int:level_index> 之前，否则会被后者吞掉
    path('challenge/records', challenge_records, name='challenge-records'),
    path(
        'challenge/<int:level_index>/submit',
        challenge_submit,
        name='challenge-submit',
    ),
    path('challenge/<int:level_index>', challenge_detail, name='challenge-detail'),
]
