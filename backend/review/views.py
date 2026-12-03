"""
M4 复习模式接口

当前实现：用户 ID 暂硬编码为 1（演示用户），等 M1 shangfendaji 合入 UserProfile + JWT 后，
把 user_id 改为从 request.user（CustomUser）或 JWT payload 解析。

接口列表（SPEC §4.2 接口 #15-18）：
  GET  /api/v1/review/                    — 当前用户复习计划（可 ?only_due=true）
  POST /api/v1/review/init/               — 批量初始化复习项（给一批 poem_id 创建 ReviewItem）
  POST /api/v1/review/record/             — 上报答题结果（触发 mastery 计算 + 下次复习排期）
  GET  /api/v1/review/stats/              — 复习统计（due 数 / 总条目 / mastery 平均）
"""
from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import ReviewItem
from .serializers import (
    ReviewItemSerializer,
    ReviewRecordSerializer,
)

# ===== 占位常量：M1 合入后删除，改为 JWT 解析 =====
DEMO_USER_ID = 1


def _ok(data=None, message='ok', code=0):
    return Response({'code': code, 'message': message, 'data': data})


@api_view(['GET'])
def review_list(request):
    """GET /api/v1/review/ —— 复习计划列表

    Query params:
      only_due=true      仅到期的（next_review_at<=now）
      sort=mastery_asc   mastery 升序（默认，最低优先复习）
      sort=next_review   按 next_review_at 升序
      sort=wrong_count   错题数降序
    """
    user_id = DEMO_USER_ID  # TODO: M1 合入后改为 JWT 解析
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
def review_init(request):
    """POST /api/v1/review/init/ —— 批量初始化复习项

    body: { "poem_ids": [1, 2, 3] }
    规则：已存在的 poem_id 不重复创建（get_or_create），初始 mastery=20 + next_review_at=now
    """
    user_id = DEMO_USER_ID  # TODO: M1 合入后改为 JWT 解析
    poem_ids = request.data.get('poem_ids')
    if not poem_ids or not isinstance(poem_ids, list):
        return _ok(message='poem_ids 必须是非空数组', code=400), status.HTTP_400_BAD_REQUEST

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
def review_record(request):
    """POST /api/v1/review/record/ —— 上报答题结果（触发 SPEC §3.4 算法）

    body: { "poem_id": 123, "is_correct": true }
    """
    ser = ReviewRecordSerializer(data=request.data)
    ser.is_valid(raise_exception=True)

    user_id = DEMO_USER_ID  # TODO: M1 合入后改为 JWT 解析
    poem_id = ser.validated_data['poem_id']
    is_correct = ser.validated_data['is_correct']

    item = ReviewItem.objects.filter(user_id=user_id, poem_id=poem_id).first()
    if not item:
        return _ok(message=f'该 poem_id 尚未初始化复习项，请先调用 /api/v1/review/init/', code=404), status.HTTP_404_NOT_FOUND

    item.record_result(is_correct=is_correct)
    out = ReviewItemSerializer(item).data
    return _ok(out)


@api_view(['GET'])
def review_stats(request):
    """GET /api/v1/review/stats/ —— 复习统计

    返回：
      total        总复习项数
      due          到期数（next_review_at<=now）
      mastery_avg  掌握度均值
      mastery_dist mastery 分段计数（0-30 / 31-60 / 61-80 / 81-100）
    """
    user_id = DEMO_USER_ID  # TODO: M1 合入后改为 JWT 解析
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
