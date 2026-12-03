"""poems 路由 —— 挂在 /api/v1/ 下（见 poetry_platform/urls.py 第 15 行）

接口编号对应 docs/技术规范.md §4.2：
    #4 GET    /api/v1/poems          诗词列表 / 筛选（朝代/作者/标签/关键字 + 分页）
    #5 POST   /api/v1/poems          新增诗词（G3 手工录入）
    #6 PUT    /api/v1/poems/{id}     修改诗词
    #7 DELETE /api/v1/poems/{id}     删除诗词
    G12 POST  /api/v1/poems/import   批量导入（JSON / CSV）

路径同时注册带斜杠与不带斜杠两种写法：SPEC 里写的是不带斜杠，项目里
review、poets 两个模块的既有路由是带斜杠的，两种都收下最省心。
"""
from django.urls import path

from . import views

urlpatterns = [
    path('poems', views.poem_collection, name='poem-collection'),
    path('poems/', views.poem_collection, name='poem-collection-slash'),
    path('poems/import', views.poem_import, name='poem-import'),
    path('poems/import/', views.poem_import, name='poem-import-slash'),
    path('poems/<int:pk>', views.poem_detail, name='poem-detail'),
    path('poems/<int:pk>/', views.poem_detail, name='poem-detail-slash'),
]
