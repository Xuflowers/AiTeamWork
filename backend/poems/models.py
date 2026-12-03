"""
poems app — M2 诗词库

当前只定义最小 Poem 模型（供 M4 review 的外键 poem_id 引用）。
完整 CRUD / 批量导入（G12）由 yefan123123 在 feature/poem-crud 分支实现。
"""
from django.db import models


class Poem(models.Model):
    """诗词主体（最小字段集）

    字段说明：
    - title / poet_name / dynasty / content / translation / appreciation / tags 由 M2 负责人扩展
    - poems 表的完整字段清单见 docs/技术规范.md §3.1
    """

    poet = models.ForeignKey(
        'poets.Poet',
        related_name='poems',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    content = models.TextField(help_text='诗词正文')
    translation = models.TextField(blank=True, default='')
    appreciation = models.TextField(blank=True, default='')
    tags = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = 'poems'
        ordering = ['poet', 'title']

    def __str__(self):
        return f'{self.title}'
