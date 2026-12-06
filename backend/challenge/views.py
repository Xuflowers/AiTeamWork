"""M3 闯关模式接口（SPEC §4.2 接口 #9–12）

接口列表：
  GET  /api/v1/levels                          — 动态关卡列表（#9）
  GET  /api/v1/challenge/{level_index}         — 第 N 关的 5 道随机题（#10）
  POST /api/v1/challenge/{level_index}/submit  — 提交作答并判分（#11）

用户 ID 取自 JWT payload 的 ``request.user``（M1 的 JWTAuthentication 已解析）。
统一响应体复用 users.responses.ok（SPEC §4.1）。
"""
from django.db import IntegrityError
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from users.responses import ok

from . import services
from .models import ChallengeRecord
from .serializers import (
    ChallengeDetailSerializer,
    GradedResultSerializer,
    LevelListSerializer,
    LevelSummarySerializer,
    QuestionSerializer,
    RecordsListSerializer,
    SubmitSerializer,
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


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def challenge_submit(request, level_index: int):
    """POST /api/v1/challenge/{level_index}/submit —— 提交作答并判分

    每题 20 分，答错不得分不扣分；>= 60 分通关（SPEC §3.3）。
    同一用户同一关只保留历史最高分：低于或等于旧记录不覆盖。
    """
    # 先判定关卡是否可出题：越界/素材不足一律 404，与提交内容无关
    _, error = services.build_level(level_index)
    if error:
        return Response(
            {'code': 40401, 'message': error, 'data': None},
            status=status.HTTP_404_NOT_FOUND,
        )

    payload = SubmitSerializer.build(request.data)
    graded, error = services.grade_level(level_index, payload['answers'])
    if error:
        # 建题与判分之间题库发生变化的极端情形，保持同一错误口径
        return Response(
            {'code': 40401, 'message': error, 'data': None},
            status=status.HTTP_404_NOT_FOUND,
        )

    try:
        record, created = ChallengeRecord.objects.get_or_create(
            user_id=request.user.pk,
            level_index=level_index,
            defaults={
                'score': graded['score'],
                'max_score': graded['max_score'],
                'passed': graded['passed'],
            },
        )
    except IntegrityError:
        # 并发重复提交：唯一约束兜底，回退为读取已存在记录
        record = ChallengeRecord.objects.get(
            user_id=request.user.pk, level_index=level_index,
        )
        created = False

    best_updated = False
    if created:
        best_updated = True
    elif graded['score'] > record.score:
        record.score = graded['score']
        record.max_score = graded['max_score']
        record.passed = graded['passed']
        record.save(update_fields=['score', 'max_score', 'passed', 'updated_at'])
        best_updated = True

    # M3/M4 跨模块联动：答错的诗词自动入复习队列（幂等，review 出问题不影响闯关返回）
    try:
        from review.services import enqueue_wrong_poems
        enqueue_wrong_poems(request.user.pk, graded['details'])
    except Exception:  # noqa: BLE001
        pass

    return ok(GradedResultSerializer.build(
        level_index, graded, record.score, best_updated,
    ))


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def challenge_records(request):
    """GET /api/v1/challenge/records —— 我的闯关成绩

    只返回当前登录用户的记录，按关卡序号升序（SPEC §4.2 接口 #12）。
    """
    records = ChallengeRecord.objects.filter(
        user_id=request.user.pk,
    ).order_by('level_index')

    return ok(RecordsListSerializer.build(records))
