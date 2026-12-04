"""M3 闯关序列化器（SPEC §4.2 接口 #9–12）

关卡不落库，因此这里是普通 ``Serializer`` 而非 ``ModelSerializer``：
它把「关卡序号 + 该用户的闯关记录」组装成对外的关卡条目。

通关状态由「历史最高分 ≥ 通关分数线」推导，不直接采信数据库里
可能失真的 ``passed`` 列（SPEC §3.3「≥ 60 分即 passed=true」）。
"""
from rest_framework import serializers

from . import services


class LevelSummarySerializer(serializers.Serializer):
    """单个关卡条目（关卡列表 data.list 的元素）"""

    level_index = serializers.IntegerField(help_text='关卡序号，从 0 起')
    name = serializers.CharField(help_text='关卡名，如「第 1 关」')
    difficulty = serializers.IntegerField(help_text='难度星级 1-5')
    question_count = serializers.IntegerField(help_text='每关题数，固定 5')
    max_score = serializers.IntegerField(help_text='满分，固定 100')
    best_score = serializers.IntegerField(help_text='当前用户在该关的历史最高分')
    passed = serializers.BooleanField(help_text='是否已通关（历史最高分 >= 60）')
    attempted = serializers.BooleanField(help_text='当前用户是否挑战过该关')

    @classmethod
    def from_record(cls, level_index: int, record=None):
        """由关卡序号与该用户的闯关记录构造条目。"""
        best_score = record.score if record else 0
        return cls({
            'level_index': level_index,
            'name': f'第 {level_index + 1} 关',
            'difficulty': services.difficulty_stars(level_index),
            'question_count': services.QUESTIONS_PER_LEVEL,
            'max_score': services.MAX_SCORE,
            'best_score': best_score,
            'passed': best_score >= services.PASS_SCORE,
            'attempted': record is not None,
        }).data


class LevelListSerializer(serializers.Serializer):
    """关卡列表响应体 data"""

    list = LevelSummarySerializer(many=True)
    total = serializers.IntegerField(help_text='总关卡数 = 诗词总数 // 5')
    questions_per_level = serializers.IntegerField(help_text='每关题数，固定 5')
    pass_score = serializers.IntegerField(help_text='通关分数线，固定 60')
