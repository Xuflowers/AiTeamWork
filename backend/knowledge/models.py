"""知识库资料表（RAG 原始文档登记）

一份资料 = 一个上传文件 + 一条记录；文件本体存在 settings.KB_DIR 下，
向量存在 Chroma（服务模式）里，本表只记元数据与入库状态。

`ingested` 的含义（课程要求文档表带入库状态）：
- False：已上传但还没写进向量库（或上次入库失败），检索查不到它；
- True ：已切块并写入 Chroma，`chunk_count` 是写入的块数。

重新入库时先按 doc_id 删旧块再写新块，避免同一份资料在库里留两份。
"""
from django.conf import settings
from django.db import models


class KbDocument(models.Model):
    """管理员上传的学习资料（诗词赏析、诗人年谱、课程讲义等）。

    kind 区分两类用途：
    - DOC  ：学习资料，入库后供 AI 检索（RAG）；
    - POEM ：诗词数据文件（csv/json/txt/md），解析后导入诗词库，
             导入的诗词会直接出现在「诗词库管理」页，与手工新增的展示一致。
    """

    KIND_DOC = 'DOC'
    KIND_POEM = 'POEM'
    KIND_CHOICES = [
        (KIND_DOC, '学习资料'),
        (KIND_POEM, '诗词数据'),
    ]

    title = models.CharField('资料标题', max_length=200)
    kind = models.CharField('资料类型', max_length=10, choices=KIND_CHOICES, default=KIND_DOC)
    original_name = models.CharField('原始文件名', max_length=255)
    disk_name = models.CharField('磁盘文件名', max_length=255, unique=True)
    ext = models.CharField('扩展名', max_length=10)
    size = models.BigIntegerField('字节数', default=0)

    ingested = models.BooleanField('已入库', default=False)
    chunk_count = models.IntegerField('切块数', default=0)
    error = models.CharField('最近一次入库错误', max_length=500, blank=True, default='')

    # 诗词数据专用：是否导入过诗词库、累计新增条数（重复导入计入跳过，不重复计数）
    poem_imported = models.BooleanField('已导入诗词库', default=False)
    poem_imported_count = models.IntegerField('累计导入条数', default=0)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='上传人',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='kb_documents',
    )
    created_at = models.DateTimeField('上传时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        db_table = 'kb_documents'
        ordering = ['-created_at']
        verbose_name = '知识库资料'
        verbose_name_plural = '知识库资料'

    def __str__(self):
        return self.title
