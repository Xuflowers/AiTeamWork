"""M3 闯关模式接口（SPEC §4.2 接口 #9–12）

接口列表：
  GET  /api/v1/levels/                          — 动态关卡列表（#9）

用户 ID 从 JWT payload 解析（request.user.pk），与 M4 复习模块一致。
"""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import services
from .models import ChallengeRecord


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def level_list(request):
    """GET /api/v1/levels/ —— 动态关卡列表

    关卡数 = ⌊诗词总数 / 5⌋，随诗词库新增自动增加（SPEC §3.3）。
    """
    user_id = request.user.pk
    total = services.total_levels()

    records = {
        record.level_index: record
        for record in ChallengeRecord.objects.filter(user_id=user_id)
    }

    levels = [
        services.level_summary(index, records.get(index))
        for index in range(total)
    ]

    return Response({
        'code': 0,
        'message': 'ok',
        'data': {
            'list': levels,
            'total': total,
            'questions_per_level': services.QUESTIONS_PER_LEVEL,
            'pass_score': services.PASS_SCORE,
        },
    })
