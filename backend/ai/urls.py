"""
AI 智能助手 v1.5 路由

统一前缀：/api/v1/ai/（由 poetry_platform/urls.py 的 include 挂载）
接口清单见 docs/agents/v1.5-scope.md + docs/技术规范.md §4.5
"""

from django.urls import path

from . import views

urlpatterns = [
    path('status', views.ai_status, name='ai-status'),     # #27 GET  可用性探测
    path('chat', views.ai_chat, name='ai-chat'),           # #24 POST 多轮对话
    path('explain', views.ai_explain, name='ai-explain'),  # #26 POST 错题讲解
    path('search', views.ai_search, name='ai-search'),   # #25 POST 自然语言搜诗
]
