"""M1/M5 用户资料模型。

保留 Django 自带 ``auth.User``，用 ``UserProfile`` 一对一挂载业务字段，
不自定义用户模型、不采用多表继承（见 SPEC §3.1 表结构）。

术语对齐 GLOSSARY.md：管理员（ADMIN）、普通用户（USER）。
"""
from django.conf import settings
from django.db import DatabaseError, models
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    """用户业务资料，与账号一对一。"""

    ROLE_ADMIN = "ADMIN"
    ROLE_USER = "USER"
    ROLE_CHOICES = [
        (ROLE_ADMIN, "管理员"),
        (ROLE_USER, "普通用户"),
    ]

    STATUS_ACTIVE = "ACTIVE"
    STATUS_DISABLED = "DISABLED"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "正常"),
        (STATUS_DISABLED, "已禁用"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name="用户",
    )
    role = models.CharField("角色", max_length=10, choices=ROLE_CHOICES, default=ROLE_USER)
    status = models.CharField("状态", max_length=10, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "user_profiles"
        verbose_name = "用户资料"
        verbose_name_plural = "用户资料"

    def __str__(self):
        return f"{self.user.username} ({self.role})"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    """账号创建时补建资料，默认角色按统一策略给出。

    资料表不存在时静默跳过：迁移回滚后应用仍在运行，此时创建账号
    不应因为缺表而崩溃（下次迁移前资料功能本就不可用）。
    """
    if not created:
        return
    try:
        UserProfile.objects.get_or_create(
            user=instance,
            defaults={
                "role": UserProfile.ROLE_ADMIN if instance.is_superuser else UserProfile.ROLE_USER
            },
        )
    except DatabaseError:
        pass
