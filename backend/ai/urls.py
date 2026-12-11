"""
AI 智能助手 v1.5 路由

统一前缀：/api/v1/ai/
接口清单见 docs/agents/v1.5-scope.md + docs/技术规范.md §4.5

#24 POST /ai/chat     — 多轮对话
#25 POST /ai/search   — 自然语言搜诗（willow-yo 负责）
#26 POST /ai/explain  — 错题讲解（带缓存）
#27 GET  /ai/status   — 可用性探测（永远 200）
"""

from django.urls import path

urlpatterns = [
    # T1.x 各接口由组长/woody 分别实现后填这里
]
