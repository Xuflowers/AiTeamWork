"""
users app — M1 登录/注册 + M5 管理员/用户

CustomUser 替代 Django 内置 User，加 role 字段（ADMIN / USER）。
M1 负责人 shangfendaji 在 feature/auth-login 中实现：注册、登录、JWT、权限拦截。
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


class CustomUser(AbstractUser):
    """项目用户模型

    role 决定菜单可见性与接口权限：
      - ADMIN：M5 管理员权限，可访问 /admin 页面 + /api/v1/admin/*
      - USER：学习用户，只能访问 M2/M3/M4/M6 学习功能
    status 为未来扩展预留（禁用账户等）。
    """

    class Roles(models.TextChoices):
        ADMIN = 'ADMIN', '管理员'
        USER = 'USER', '普通用户'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', '正常'
        DISABLED = 'DISABLED', '已禁用'

    role = models.CharField(
        max_length=10,
        choices=Roles.choices,
        default=Roles.USER,
        help_text='角色：ADMIN 管理员 / USER 普通用户',
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
        help_text='账户状态：ACTIVE 正常 / DISABLED 已禁用',
    )

    class Meta:
        db_table = 'users'
        verbose_name = '用户'
        verbose_name_plural = '用户'

    def __str__(self):
        return f'{self.username} ({self.role})'

    @property
    def is_admin(self) -> bool:
        return self.role == self.Roles.ADMIN

    @property
    def is_active_user(self) -> bool:
        return self.status == self.Status.ACTIVE
