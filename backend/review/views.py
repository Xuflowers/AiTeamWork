"""
M4 复习模式接口（已接入 M1 JWT 认证）

SPEC §4.2 接口 #15-18
用户 ID 从 JWT payload 解析（request.user.pk），M1 合入后已生效。

接口列表：
  GET  /api/v1/review/                    — 当前用户复习计划（可 ?only_due=true ?sort=）
  POST /api/v1/review/init/               — 批量初始化复习项
  POST /api/v1/review/record/             — 上报答题结果（触发 mastery 算法）
  GET  /api/v1/review/stats/              — 复习统计
"""
from django.db.models import Avg
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from poetry_platform.codes import CODE_BAD_REQUEST, CODE_NOT_FOUND

from .models import ReviewItem
from .serializers import ReviewItemSerializer, ReviewRecordSerializer


def _ok(data=None, message='ok', code=0, status_code=None):
    """统一响应体；status_code 为 None 时默认 200 OK"""
    resp = Response({'code': code, 'message': message, 'data': data})
    if status_code is not None:
        resp.status_code = status_code
    return resp


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def review_list(request):
    """GET /api/v1/review/ —— 复习计划列表"""
    user_id = request.user.pk
    qs = ReviewItem.objects.filter(user_id=user_id)

    only_due = request.query_params.get('only_due', '').lower() == 'true'
    if only_due:
        qs = qs.filter(next_review_at__lte=timezone.now())

    sort = request.query_params.get('sort', 'mastery_asc')
    sort_map = {
        'mastery_asc': 'mastery',
        'next_review': 'next_review_at',
        'wrong_count': '-wrong_count',
    }
    qs = qs.order_by(sort_map.get(sort, 'mastery'))

    ser = ReviewItemSerializer(qs, many=True)
    return _ok(ser.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def review_init(request):
    """POST /api/v1/review/init/ —— 批量初始化复习项（幂等）"""
    user_id = request.user.pk
    poem_ids = request.data.get('poem_ids')
    if not poem_ids or not isinstance(poem_ids, list):
        return _ok(message='poem_ids 必须是非空数组', code=CODE_BAD_REQUEST, status_code=status.HTTP_400_BAD_REQUEST)

    created_count = 0
    skipped_count = 0
    for pid in poem_ids:
        obj, created = ReviewItem.objects.get_or_create(
            user_id=user_id,
            poem_id=pid,
            defaults={
                'mastery': 20,
                'next_review_at': timezone.now(),
            },
        )
        if created:
            created_count += 1
        else:
            skipped_count += 1

    return _ok({'created': created_count, 'skipped': skipped_count})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def review_record(request):
    """POST /api/v1/review/record/ —— 上报答题结果"""
    ser = ReviewRecordSerializer(data=request.data)
    ser.is_valid(raise_exception=True)

    user_id = request.user.pk
    poem_id = ser.validated_data['poem_id']
    is_correct = ser.validated_data['is_correct']

    item = ReviewItem.objects.filter(user_id=user_id, poem_id=poem_id).first()
    if not item:
        return _ok(
            message=f'该 poem_id 尚未初始化复习项，请先调用 /api/v1/review/init/',
            code=CODE_NOT_FOUND,
            status_code=status.HTTP_404_NOT_FOUND,
        )

    item.record_result(is_correct=is_correct)
    return _ok(ReviewItemSerializer(item).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def review_stats(request):
    """GET /api/v1/review/stats/ —— 复习统计"""
    user_id = request.user.pk
    qs = ReviewItem.objects.filter(user_id=user_id)

    total = qs.count()
    due = qs.filter(next_review_at__lte=timezone.now()).count()
    mastery_avg = round(qs.aggregate(avg=Avg('mastery'))['avg'] or 0, 1)

    mastery_dist = {
        '0-30': qs.filter(mastery__lte=30).count(),
        '31-60': qs.filter(mastery__gte=31, mastery__lte=60).count(),
        '61-80': qs.filter(mastery__gte=61, mastery__lte=80).count(),
        '81-100': qs.filter(mastery__gte=81).count(),
    }

    return _ok({
        'total': total,
        'due': due,
        'mastery_avg': mastery_avg,
        'mastery_dist': mastery_dist,
    })
