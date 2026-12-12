"""
M6 诗人生平时间线接口（全部公开，无需登录）

接口列表（与 SPEC §4.2 对齐）：
  GET  /api/v1/poets/             — 诗人列表（支持 ?dynasty= ?keyword= ?page=）
  GET  /api/v1/poets/{id}/        — 诗人详情 + 时间线（events 按 year 升序，prefetch_related 预取）
  GET  /api/v1/poets/{id}/events/ — 仅事件列表（?from_year= ?to_year=）

全部 FBV + 统一响应体 {code: 0, message: 'ok', data: ...} —— 和 M4 review 风格一致，前端 request.js 拦截器直接解包。
"""
from django.db.models import Q
from django.core.paginator import Paginator, EmptyPage
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from poetry_platform.codes import CODE_BAD_REQUEST, CODE_NOT_FOUND

from .models import Poet, PoetEvent
from .serializers import (
    PoetSerializer,
    PoetTimelineSerializer,
    PoetEventSerializer,
)


# ---------- 统一响应体 ----------

def _ok(data=None, message='ok', code=0, status_code=None):
    """统一响应体"""
    resp = Response({'code': code, 'message': message, 'data': data})
    if status_code is not None:
        resp.status_code = status_code
    return resp


# ---------- 接口实现 ----------

@api_view(['GET'])
def poet_list(request):
    """GET /api/v1/poets/ —— 诗人列表（支持过滤 + 分页）

    Query params:
      dynasty       可选，朝代过滤（如 ?dynasty=唐）
      keyword       可选，模糊匹配 name / bio
      page          可选，第几页（默认 1）
      page_size     可选，每页条数（默认 10，最大 50）
    """
    qs = Poet.objects.all()
    dynasty = request.query_params.get('dynasty')
    keyword = request.query_params.get('keyword')
    if dynasty:
        qs = qs.filter(dynasty=dynasty)
    if keyword:
        qs = qs.filter(Q(name__icontains=keyword) | Q(bio__icontains=keyword))

    try:
        page_no = int(request.query_params.get('page', 1))
        # 诗人档案数量通常不大（几百量级），默认给大 page_size 避免前端还要加分页控件
        page_size = min(int(request.query_params.get('page_size', 1000)), 5000)
    except ValueError:
        return _ok(message='page / page_size 必须是数字', code=CODE_BAD_REQUEST, status_code=status.HTTP_400_BAD_REQUEST)

    pager = Paginator(qs, page_size)
    try:
        page = pager.page(page_no)
    except EmptyPage:
        page = pager.page(pager.num_pages)

    ser = PoetSerializer(page.object_list, many=True)
    return _ok({
        'list': ser.data,
        'total': pager.count,
        'page': page_no,
        'page_size': page_size,
        'pages': pager.num_pages,
    })


@api_view(['GET'])
def poet_timeline(request, pk):
    """GET /api/v1/poets/{id}/ —— 诗人详情 + 时间线

    关键：用 .prefetch_related('events') 预取嵌套事件，避免 N+1；events 已按 Meta ordering 自动 year 升序。
    """
    poet = Poet.objects.prefetch_related('events').filter(pk=pk).first()
    if not poet:
        return _ok(message='诗人不存在', code=CODE_NOT_FOUND, status_code=status.HTTP_404_NOT_FOUND)
    ser = PoetTimelineSerializer(poet)
    return _ok(ser.data)


@api_view(['GET'])
def poet_event_list(request, poet_id):
    """GET /api/v1/poets/{id}/events/ —— 单独事件列表

    Query params:
      from_year / to_year  可选，年份区间过滤
    """
    qs = PoetEvent.objects.filter(poet_id=poet_id)
    from_y = request.query_params.get('from_year')
    to_y = request.query_params.get('to_year')
    if from_y:
        qs = qs.filter(year__gte=int(from_y))
    if to_y:
        qs = qs.filter(year__lte=int(to_y))
    ser = PoetEventSerializer(qs, many=True)
    return _ok(ser.data)
