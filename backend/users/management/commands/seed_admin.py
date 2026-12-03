"""
seed_admin —— 初始化演示用管理员账号

用法：
    python manage.py seed_admin                  # 默认 admin / 123456
    python manage.py seed_admin --username root  # 指定用户名
    python manage.py seed_admin --password xyz   # 指定密码

幂等：已存在时仅更新 role / 重置密码，不会重复创建。
密码通过 Django 内置 set_password（PBKDF2-SHA256）加盐哈希，不存明文。
"""
from django.core.management.base import BaseCommand
from users.models import CustomUser


DEFAULT_USERNAME = 'admin'
DEFAULT_PASSWORD = '123456'


class Command(BaseCommand):
    help = '创建或更新演示管理员账号（默认 admin / 123456）'

    def add_arguments(self, parser):
        parser.add_argument('--username', default=DEFAULT_USERNAME, help='管理员用户名')
        parser.add_argument('--password', default=DEFAULT_PASSWORD, help='管理员密码')

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']

        user, created = CustomUser.objects.get_or_create(
            username=username,
            defaults={
                'role': CustomUser.Roles.ADMIN,
                'status': CustomUser.Status.ACTIVE,
                'is_staff': True,
                'is_superuser': True,
                'email': f'{username}@example.com',
            },
        )

        # 确保角色正确（防止已有普通用户被覆盖时漏掉 role）
        user.role = CustomUser.Roles.ADMIN
        user.status = CustomUser.Status.ACTIVE
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.set_password(password)   # Django PBKDF2 加盐哈希
        user.save()

        if created:
            self.stdout.write(
                self.style.SUCCESS(
                    f'✓ 已创建管理员: username={username}  password={password}'
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f'! 已存在用户 {username}，已更新 role=ADMIN 并重设密码为 {password}'
                )
            )
