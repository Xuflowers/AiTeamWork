"""M3 闯关模式接口（SPEC §4.2 接口 #9–12）

接口列表：
  GET  /api/v1/levels                    — 动态关卡列表（#9）
  GET  /api/v1/challenge/{level_index}   — 第 N 关的 5 道随机题（#10）

用户 ID 取自 JWT payload 的 ``request.user``（M1 的 JWTAuthentication 已解析）。
统一响应体复用 users.responses.ok（SPEC §4.1）。
"""
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.responses import ok

from . import services
from .models import ChallengeRecord
from .serializers import (
    ChallengeDetailSerializer,
    LevelListSerializer,
    LevelSummarySerializer,
    QuestionSerializer,
)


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
        LevelSummarySerializer.build(index, records.get(index))
        for index in range(total)
    ]

    return ok(LevelListSerializer.build(levels, total))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def challenge_detail(request, level_index: int):
    """GET /api/v1/challenge/{level_index} —— 第 N 关的 5 道随机题

    题目不下发答案与解析；同一关连续请求返回同一批题目（种子固定）。
    """
    questions, error = services.build_level(level_index)
    if error:
        return Response(
            {'code': 40401, 'message': error, 'data': None},
            status=status.HTTP_404_NOT_FOUND,
        )

    record = ChallengeRecord.objects.filter(
        user_id=request.user.pk, level_index=level_index,
    ).first()

    public = [QuestionSerializer.build(services.public_question(q)) for q in questions]
    return ok(ChallengeDetailSerializer.build(level_index, public, record))
