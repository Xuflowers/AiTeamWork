"""M3 闯关序列化器（SPEC §4.2 接口 #9–12）

关卡不落库，因此这里是普通 ``Serializer`` 而非 ``ModelSerializer``。

用法约定：**先校验、再输出**。``LevelSummarySerializer`` 与
``LevelListSerializer`` 都通过 ``build()`` 构造函数化：它内部调用
``is_valid(raise_exception=True)`` 走完整字段校验（类型、范围），
校验通过后才返回 ``.data``。这样字段契约由序列化器强制，而不是
仅做一次浅层的值转换。

通关状态由「历史最高分 >= 通关分数线」推导，不直接采信数据库里
可能失真的 ``passed`` 列（SPEC §3.3「>= 60 分即 passed=true」）。
"""
from rest_framework import serializers

from . import services


class LevelSummarySerializer(serializers.Serializer):
    """单个关卡条目（关卡列表 data.list 的元素）"""

    level_index = serializers.IntegerField(
        min_value=0, help_text='关卡序号，从 0 起',
    )
    name = serializers.CharField(max_length=50, help_text='关卡名，如「第 1 关」')
    difficulty = serializers.IntegerField(
        min_value=1, max_value=services.MAX_DIFFICULTY, help_text='难度星级 1-5',
    )
    question_count = serializers.IntegerField(
        min_value=1, help_text='每关题数，固定 5',
    )
    max_score = serializers.IntegerField(min_value=1, help_text='满分，固定 100')
    best_score = serializers.IntegerField(
        min_value=0, help_text='当前用户在该关的历史最高分',
    )
    passed = serializers.BooleanField(help_text='是否已通关（历史最高分 >= 60）')
    attempted = serializers.BooleanField(help_text='当前用户是否挑战过该关')

    @classmethod
    def build(cls, level_index: int, record=None):
        """由关卡序号与该用户的闯关记录构造并校验条目。"""
        best_score = record.score if record else 0
        serializer = cls(data={
            'level_index': level_index,
            'name': f'第 {level_index + 1} 关',
            'difficulty': services.difficulty_stars(level_index),
            'question_count': services.QUESTIONS_PER_LEVEL,
            'max_score': services.MAX_SCORE,
            'best_score': best_score,
            'passed': best_score >= services.PASS_SCORE,
            'attempted': record is not None,
        })
        serializer.is_valid(raise_exception=True)
        return serializer.data


class LevelListSerializer(serializers.Serializer):
    """关卡列表响应体 data"""

    list = LevelSummarySerializer(many=True)
    total = serializers.IntegerField(min_value=0, help_text='总关卡数 = 诗词总数 // 5')
    questions_per_level = serializers.IntegerField(
        min_value=1, help_text='每关题数，固定 5',
    )
    pass_score = serializers.IntegerField(min_value=1, help_text='通关分数线，固定 60')

    @classmethod
    def build(cls, levels, total: int):
        """组装并校验关卡列表响应体。"""
        serializer = cls(data={
            'list': levels,
            'total': total,
            'questions_per_level': services.QUESTIONS_PER_LEVEL,
            'pass_score': services.PASS_SCORE,
        })
        serializer.is_valid(raise_exception=True)
        return serializer.data

class QuestionSerializer(serializers.Serializer):
    """单道题（出题响应的 data.questions 元素，不含答案与解析）"""

    question_id = serializers.CharField(help_text='题目标识，提交判分时回传')
    type = serializers.ChoiceField(
        choices=services.QUESTION_TYPES, help_text='题型',
    )
    type_label = serializers.CharField(max_length=10, help_text='题型中文标签')
    stem = serializers.CharField(help_text='题干')
    options = serializers.JSONField(
        allow_null=True, required=False, help_text='选项或辅助载荷，因题型而异',
    )
    payload = serializers.JSONField(
        required=False, help_text='供前端渲染的附加信息',
    )

    @classmethod
    def build(cls, question: dict):
        serializer = cls(data=question)
        serializer.is_valid(raise_exception=True)
        return serializer.data


class ChallengeDetailSerializer(serializers.Serializer):
    """关卡详情响应体 data"""

    level_index = serializers.IntegerField(min_value=0)
    name = serializers.CharField(max_length=50)
    difficulty = serializers.IntegerField(min_value=1, max_value=services.MAX_DIFFICULTY)
    questions = QuestionSerializer(many=True)
    max_score = serializers.IntegerField(min_value=1)
    pass_score = serializers.IntegerField(min_value=1)
    points_per_question = serializers.IntegerField(min_value=1)
    best_score = serializers.IntegerField(min_value=0)
    passed = serializers.BooleanField()

    @classmethod
    def build(cls, level_index: int, questions, record=None):
        best_score = record.score if record else 0
        serializer = cls(data={
            'level_index': level_index,
            'name': f'第 {level_index + 1} 关',
            'difficulty': services.difficulty_stars(level_index),
            'questions': questions,
            'max_score': services.MAX_SCORE,
            'pass_score': services.PASS_SCORE,
            'points_per_question': services.POINTS_PER_QUESTION,
            'best_score': best_score,
            'passed': best_score >= services.PASS_SCORE,
        })
        serializer.is_valid(raise_exception=True)
        return serializer.data


class SubmitAnswerSerializer(serializers.Serializer):
    """单条作答：题目标识 + 用户答案"""

    question_id = serializers.CharField(help_text='题目标识，由出题接口下发')
    answer = serializers.JSONField(help_text='用户作答，格式因题型而异')


class SubmitSerializer(serializers.Serializer):
    """POST /api/v1/challenge/{levelIndex}/submit 请求体"""

    answers = SubmitAnswerSerializer(many=True, allow_empty=False)

    @classmethod
    def build(cls, payload):
        serializer = cls(data=payload)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class GradedDetailSerializer(serializers.Serializer):
    """逐题判分明细"""

    question_id = serializers.CharField()
    poem_id = serializers.IntegerField(min_value=1, help_text='该题所属诗词 id，供前端调 AI 讲解')
    type = serializers.ChoiceField(choices=services.QUESTION_TYPES)
    type_label = serializers.CharField(max_length=10)
    stem = serializers.CharField()
    your_answer = serializers.JSONField(allow_null=True)
    correct_answer = serializers.JSONField()
    correct = serializers.BooleanField()
    analysis = serializers.CharField()
    points = serializers.IntegerField(min_value=0)


class GradedResultSerializer(serializers.Serializer):
    """提交判分的响应体 data"""

    level_index = serializers.IntegerField(min_value=0)
    score = serializers.IntegerField(min_value=0)
    max_score = serializers.IntegerField(min_value=1)
    pass_score = serializers.IntegerField(min_value=1)
    passed = serializers.BooleanField()
    correct_count = serializers.IntegerField(min_value=0)
    best_score = serializers.IntegerField(min_value=0)
    best_updated = serializers.BooleanField()
    details = GradedDetailSerializer(many=True)

    @classmethod
    def build(cls, level_index: int, graded: dict, best_score: int, best_updated: bool):
        serializer = cls(data={
            'level_index': level_index,
            'score': graded['score'],
            'max_score': graded['max_score'],
            'pass_score': graded['pass_score'],
            'passed': graded['passed'],
            'correct_count': graded['correct_count'],
            'best_score': best_score,
            'best_updated': best_updated,
            'details': graded['details'],
        })
        serializer.is_valid(raise_exception=True)
        return serializer.data


class ChallengeRecordSerializer(serializers.Serializer):
    """单条闯关成绩记录"""

    level_index = serializers.IntegerField(min_value=0)
    score = serializers.IntegerField(min_value=0)
    max_score = serializers.IntegerField(min_value=1)
    passed = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class RecordsListSerializer(serializers.Serializer):
    """GET /api/v1/challenge/records 响应体 data"""

    list = ChallengeRecordSerializer(many=True)
    total = serializers.IntegerField(min_value=0)
    passed_count = serializers.IntegerField(min_value=0)
    best_score = serializers.IntegerField(min_value=0)

    @classmethod
    def build(cls, records):
        items = [
            {
                'level_index': record.level_index,
                'score': record.score,
                'max_score': record.max_score,
                # 通关状态由分数推导，与关卡列表保持同一口径
                'passed': record.score >= services.PASS_SCORE,
                'created_at': record.created_at,
                'updated_at': record.updated_at,
            }
            for record in records
        ]
        serializer = cls(data={
            'list': items,
            'total': len(items),
            'passed_count': sum(1 for item in items if item['passed']),
            'best_score': max((item['score'] for item in items), default=0),
        })
        serializer.is_valid(raise_exception=True)
        return serializer.data
