"""
poets app — M6 诗人生平时间线

提供诗人档案列表、详情 + 按年份排序的生平事件时间线。
公开接口，无需登录。
"""
from django.db import models


class Poet(models.Model):
    """诗人档案"""

    class Dynasties(models.TextChoices):
        PRE_QIN = '先秦', '先秦'
        QIN = '秦', '秦'
        HAN = '汉', '汉'
        SIXTEEN = '魏晋十六国', '魏晋十六国'
        NORTH_SOUTH = '南北朝', '南北朝'
        SUI = '隋', '隋'
        TANG = '唐', '唐'
        FIVE_DYNASTIES = '五代', '五代'
        SONG = '宋', '宋'
        YUAN = '元', '元'
        MING = '明', '明'
        QING = '清', '清'
        MODERN = '近现代', '近现代'
        OTHER = '其他', '其他'

    name = models.CharField(max_length=50, db_index=True)
    dynasty = models.CharField(max_length=20, choices=Dynasties.choices, db_index=True)
    birth_year = models.SmallIntegerField(null=True, blank=True, help_text='如 701；未知留空')
    death_year = models.SmallIntegerField(null=True, blank=True, help_text='如 762；未知留空')
    bio = models.TextField(blank=True, help_text='简要生平介绍')

    class Meta:
        db_table = 'poets'
        ordering = ['dynasty', 'birth_year']

    def __str__(self):
        return f'{self.name}（{self.dynasty}）'


class PoetEvent(models.Model):
    """诗人生平事件 —— 按 year 排序就是时间线

    G13 结论：不再存 place 坐标字段，纯时间线展示。
    """

    poet = models.ForeignKey(Poet, related_name='events', on_delete=models.CASCADE)
    year = models.SmallIntegerField(help_text='年份，如 725；公元前用负数')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)

    class Meta:
        db_table = 'poet_events'
        ordering = ['poet_id', 'year']
        constraints = [
            # 同一诗人同一年份同标题不重复
            models.UniqueConstraint(fields=['poet', 'year', 'title'], name='uq_poet_event'),
        ]

    def __str__(self):
        return f'{self.poet.name} · {self.year} · {self.title}'
