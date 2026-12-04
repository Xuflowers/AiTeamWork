"""M3 闯关模式接口（SPEC §4.2 接口 #9–12）

接口列表：
  GET  /api/v1/levels   — 动态关卡列表（#9）

用户 ID 从 JWT payload 解析（request.user.pk），与 M4 复习模块一致。
统一响应体复用 users.responses.ok（SPEC §4.1）。
"""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from users.responses import ok

from . import services
from .models import ChallengeRecord
from .serializers import LevelListSerializer, LevelSummarySerializer


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def level_list(request):
    """GET /api/v1/levels —— 动态关卡列表

    关卡数 = ⌊诗词总数 / 5⌋，随诗词库新增自动增加（SPEC §3.3）。
    """
    user_id = request.user.pk
    total = services.total_levels()

    records = {
        record.level_index: record
        for record in ChallengeRecord.objects.filter(user_id=user_id)
    }

    levels = [
        LevelSummarySerializer.from_record(index, records.get(index))
        for index in range(total)
    ]

    payload = LevelListSerializer({
        'list': levels,
        'total': total,
        'questions_per_level': services.QUESTIONS_PER_LEVEL,
        'pass_score': services.PASS_SCORE,
    }).data

    return ok(payload)
