"""
ai app 数据模型

SPEC §4.5 v1.5 新增：
  ai_explanations — 错题讲解缓存表
"""

from django.db import models


class AiExplanation(models.Model):
    """AI 错题讲解缓存（跨用户共享，命中即返回不调上游）。

    key = (poem_id, question_type)，不含 your_answer / user_id：
    讲解内容是"这首诗 + 这种题型"的通用讲解，与某一次具体作答无关。
    跨用户安全共享：不存 user_id / your_answer 等用户数据。
    """

    QUESTION_TYPE_CHOICES = [
        ('choice', '选择题'),
        ('judge', '判断题'),
        ('fill', '填空题'),
        ('match', '匹配题'),
        ('arrange', '排序题'),
    ]

    poem = models.ForeignKey(
        'poems.Poem',
        on_delete=models.CASCADE,
        related_name='ai_explanations',
        db_index=True,
    )
    question_type = models.CharField(
        max_length=20,
        choices=QUESTION_TYPE_CHOICES,
    )
    explanation = models.TextField()
    model = models.CharField(
        max_length=64,
        help_text='生成时使用的模型名，便于追溯',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'ai_explanations'
        unique_together = [('poem', 'question_type')]

    def __str__(self) -> str:
        return f'#{self.poem_id}/{self.question_type}'
