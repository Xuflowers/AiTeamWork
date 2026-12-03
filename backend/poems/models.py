"""
poems app — M2 诗词库管理

字段对齐 docs/技术规范.md §3.1：
  poems: id, title, poet_id, dynasty, content, translation, appreciation, tags(JSON)

M2 负责人：yefan123123（分支 feature/poem-crud）
接口：#4 列表 / #5 新增 / #6 修改 / #7 删除 + G12 批量导入
"""
from django.db import models

from poets.models import Poet


class Poem(models.Model):
    """诗词主体

    dynasty 单独存一份而不是只靠 poet.dynasty：
    1. 部分诗词的诗人尚未建档（poet 可为空），朝代仍要能筛选；
    2. §4.2 接口 #4 要求按朝代筛选，走 poems 表自己的索引更快。
    """

    poet = models.ForeignKey(
        'poets.Poet',
        related_name='poems',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200, db_index=True)
    dynasty = models.CharField(
        max_length=20,
        blank=True,
        default='',
        db_index=True,
        choices=Poet.Dynasties.choices,
        help_text='朝代；留空表示未知，可从诗人档案继承',
    )
    content = models.TextField(help_text='诗词正文')
    translation = models.TextField(blank=True, default='')
    appreciation = models.TextField(blank=True, default='')
    tags = models.JSONField(default=list, blank=True, help_text='标签数组，如 ["思乡", "五言绝句"]')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'poems'
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['dynasty', 'title'], name='idx_poem_dynasty_title'),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        """朝代留空时从诗人档案继承，避免出现"有诗人却没朝代"的空洞。"""
        if not self.dynasty and self.poet_id:
            self.dynasty = self.poet.dynasty or ''
        super().save(*args, **kwargs)
