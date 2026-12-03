"""
review app — M4 复习模式

核心数据模型 + 掌握度算法（SPEC §3.4）。
"""
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class ReviewItem(models.Model):
    """诗词复习项（per-user）

    掌握度 mastery 规则（SPEC §3.4）：
      - 错题首次进入：初始 20
      - 答对 +15（上限 100）；答错 -10（下限 0）

    下次复习时间 next_review_at 规则：
      mastery 0–30   → 当天（now）
      mastery 31–60  → +3 天
      mastery 61–80  → +7 天
      mastery 81–100 → +14 天
    """

    user_id = models.PositiveBigIntegerField(
        db_index=True,
        help_text='用户 ID；M1 合入前暂硬编码为 1（演示用户），之后由 JWT 解析',
    )
    poem = models.ForeignKey(
        'poems.Poem',
        related_name='review_items',
        on_delete=models.CASCADE,
    )
    wrong_count = models.PositiveIntegerField(default=0)
    right_count = models.PositiveIntegerField(default=0)
    mastery = models.PositiveSmallIntegerField(
        default=20,
        help_text='掌握度 0–100；初始 20',
    )
    next_review_at = models.DateTimeField(db_index=True)
    last_review_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'review_items'
        unique_together = [['user_id', 'poem']]
        ordering = ['user_id', 'next_review_at']

    def __str__(self):
        return f'user={self.user_id} poem={self.poem_id} mastery={self.mastery}'

    # ---------- 掌握度 + 下次复习时间（SPEC §3.4） ----------

    def _mastery_delta(self, is_correct: bool) -> int:
        return 15 if is_correct else -10

    def _clamp_mastery(self, value: int) -> int:
        return max(0, min(100, value))

    def _next_interval_days(self, mastery: int) -> int:
        if mastery <= 30:
            return 0
        if mastery <= 60:
            return 3
        if mastery <= 80:
            return 7
        return 14

    def record_result(self, is_correct: bool) -> 'ReviewItem':
        """答题后调用：更新计数器 + mastery + next_review_at + last_review_at"""
        now = timezone.now()
        if is_correct:
            self.right_count += 1
        else:
            self.wrong_count += 1

        new_mastery = self._clamp_mastery(self.mastery + self._mastery_delta(is_correct))
        self.mastery = new_mastery
        self.next_review_at = now + timedelta(days=self._next_interval_days(new_mastery))
        self.last_review_at = now
        self.save()
        return self

    def mark_reviewed(self) -> 'ReviewItem':
        """标记为已复习（手动调用：不改变 right/wrong 计数，仅更新时间 + 根据当前 mastery 排下次）"""
        now = timezone.now()
        self.next_review_at = now + timedelta(days=self._next_interval_days(self.mastery))
        self.last_review_at = now
        self.save()
        return self

    @property
    def is_due(self) -> bool:
        return self.next_review_at <= timezone.now()
