"""
URL configuration for poetry_platform project.

统一前缀：/api/v1/（所有业务接口挂在这里，admin 除外）
"""

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),

    # API v1 —— 按模块前缀分，各自 app 内实现 views + urls.py
    path('api/v1/', include('users.urls')),      # M1 登录/注册 + M5 管理员
    path('api/v1/', include('poems.urls')),      # M2 诗词库
    path('api/v1/', include('challenge.urls')),  # M3 闯关
    path('api/v1/', include('review.urls')),     # M4 复习
    path('api/v1/', include('poets.urls')),      # M6 诗人生平时间线
    path('api/v1/', include('favorites.urls')),  # 收藏 #17 #18
    path('api/v1/', include('ai.urls')),        # AI 智能助手 v1.5
    path('api/v1/', include('knowledge.urls')),  # v1.6 RAG 资料库（管理员）
]
