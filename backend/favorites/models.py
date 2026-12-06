"""
favorites app — 收藏诗词（SPEC #17 #18）

两个接口：
  POST   /api/v1/favorites/{poemId}  — 收藏（幂等，重复调用返回已有记录）
  DELETE /api/v1/favorites/{poemId}  — 取消收藏
"""
from django.db import models


class Favorite(models.Model):
    """用户收藏的诗词"""

    user = models.ForeignKey(
        'auth.User', on_delete=models.CASCADE, related_name='favorites'
    )
    poem = models.ForeignKey(
        'poems.Poem', on_delete=models.CASCADE, related_name='favorited_by'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'favorites'
        unique_together = [['user', 'poem']]
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user.username} 收藏 {self.poem.title}'
