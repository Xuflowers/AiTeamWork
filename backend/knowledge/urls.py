"""知识库管理路由（挂载于 /api/v1/ 下）

    /api/v1/knowledge/documents
    /api/v1/knowledge/documents/{id}/preview
    /api/v1/knowledge/documents/{id}/ingest
"""
from django.urls import path

from . import views

urlpatterns = [
    path('knowledge/documents', views.document_collection, name='kb-documents'),
    path('knowledge/documents/<int:doc_id>/preview', views.document_preview, name='kb-preview'),
    path('knowledge/documents/<int:doc_id>/ingest', views.document_ingest, name='kb-ingest'),
    path('knowledge/documents/<int:doc_id>/poem-preview', views.document_poem_preview, name='kb-poem-preview'),
    path('knowledge/documents/<int:doc_id>/poem-import', views.document_poem_import, name='kb-poem-import'),
    path('knowledge/documents/<int:doc_id>', views.document_detail, name='kb-document-detail'),
]
