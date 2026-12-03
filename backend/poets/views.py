"""
M6 诗人生平时间线接口（全部公开，无需登录）

接口列表（与 SPEC §4.2 对齐）：
  GET  /api/v1/poets/             — 诗人列表（支持 ?dynasty= 过滤、?keyword= 搜名字）
  GET  /api/v1/poets/{id}/        — 诗人详情（含按年份排序的 events 时间线）
  GET  /api/v1/poets/{id}/events/ — 仅事件列表（可单独按 year 区间过滤）
"""
from django.db.models import Q
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.response import Response

from .models import Poet, PoetEvent
from .serializers import (
    PoetSerializer,
    PoetTimelineSerializer,
    PoetEventSerializer,
)


class PoetListView(ListAPIView):
    """GET /api/v1/poets/ —— 诗人列表

    Query params:
      dynasty   可选，朝代过滤（如 ?dynasty=唐）
      keyword   可选，模糊匹配 name
      page / page_size  分页（DRF 默认 PageNumberPagination）
    """
    serializer_class = PoetSerializer

    def get_queryset(self):
        qs = Poet.objects.all()
        dynasty = self.request.query_params.get('dynasty')
        keyword = self.request.query_params.get('keyword')
        if dynasty:
            qs = qs.filter(dynasty=dynasty)
        if keyword:
            qs = qs.filter(Q(name__icontains=keyword))
        return qs


class PoetTimelineView(RetrieveAPIView):
    """GET /api/v1/poets/{id}/ —— 诗人详情 + 时间线（events 按 year 升序）"""
    serializer_class = PoetTimelineSerializer
    queryset = Poet.objects.all()


class PoetEventListView(ListAPIView):
    """GET /api/v1/poets/{id}/events/ —— 单独的事件列表

    Query params:
      from_year / to_year  可选，年份区间过滤
    """
    serializer_class = PoetEventSerializer

    def get_queryset(self):
        poet_id = self.kwargs['poet_id']
        qs = PoetEvent.objects.filter(poet_id=poet_id)
        from_y = self.request.query_params.get('from_year')
        to_y = self.request.query_params.get('to_year')
        if from_y:
            qs = qs.filter(year__gte=int(from_y))
        if to_y:
            qs = qs.filter(year__lte=int(to_y))
        return qs


# -------- DRF 风格的 function-based 版本：包装成统一响应体 {code, message, data} --------

def _ok(data, message='ok'):
    return Response({'code': 0, 'message': message, 'data': data})


def poet_list_fbv(request):
    """备用 FBV 版本（和 CBV 同实现）"""
    qs = Poet.objects.all()
    dynasty = request.query_params.get('dynasty')
    keyword = request.query_params.get('keyword')
    if dynasty:
        qs = qs.filter(dynasty=dynasty)
    if keyword:
        qs = qs.filter(name__icontains=keyword)
    ser = PoetSerializer(qs, many=True)
    return _ok(ser.data)


def poet_timeline_fbv(request, pk):
    poet = Poet.objects.filter(pk=pk).first()
    if not poet:
        return _ok(None, '诗人不存在'), status.HTTP_404_NOT_FOUND
    ser = PoetTimelineSerializer(poet)
    return _ok(ser.data)
