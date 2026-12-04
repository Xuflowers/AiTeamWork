"""challenge app — M3 闯关模式

数据模型（SPEC §3.1）：

- ``challenge_records``：用户某次闯关的得分与通关判定
- 关卡与题目**不落库**：关卡数由诗词总数推导（每 5 首 1 关），题目在请求时
  由诗词内容动态生成（SPEC §3.1「关卡动态生成」「题目由诗词动态生成」）

术语对齐 GLOSSARY.md：关卡（level）、闯关记录（challenge_record）。
"""
from django.db import models


class ChallengeRecord(models.Model):
    """闯关记录（per-user per-level）

    SPEC §3.3 通关规则：
      - 满分 100，每题 20 分（答错不得分，不倒扣）
      - ≥ 60 分判通关
      - 同一用户重复进入同一关：只保留历史最高分

    ``passed`` 是写入时的快照列；对外读取一律由「历史最高分 >= 60」重新推导
    （见 serializers.LevelSummarySerializer），避免列与分数不一致时对外暴露错误状态。
    """

    user_id = models.PositiveBigIntegerField(db_index=True, help_text='用户 ID，取自 JWT payload')
    level_index = models.PositiveIntegerField(help_text='关卡序号，从 0 起')
    score = models.PositiveSmallIntegerField(default=0, help_text='历史最高分，0–100')
    max_score = models.PositiveSmallIntegerField(default=100, help_text='满分，固定 100')
    passed = models.BooleanField(default=False, help_text='是否通关（score >= 60）')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'challenge_records'
        unique_together = [['user_id', 'level_index']]
        ordering = ['user_id', 'level_index']

    def __str__(self):
        return f'user={self.user_id} level={self.level_index} score={self.score}'
