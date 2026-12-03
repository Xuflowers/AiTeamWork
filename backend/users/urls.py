"""users app 路由 — M1 登录/注册 + M5 管理员。

挂载于项目根 urls.py 的 ``/api/v1/`` 前缀下。
"""
from django.urls import path

from .views import LoginView, LogoutView, RegisterView

urlpatterns = [
    path("auth/register", RegisterView.as_view(), name="auth-register"),
    path("auth/login", LoginView.as_view(), name="auth-login"),
    path("auth/logout", LogoutView.as_view(), name="auth-logout"),
]
