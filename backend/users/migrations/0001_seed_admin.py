from django.contrib.auth.hashers import make_password
from django.db import migrations


DEMO_USERNAME = "admin"
DEMO_PASSWORD = "123456"
DEMO_EMAIL = "admin@example.com"


def seed_demo_admin(apps, schema_editor):
    """创建演示用管理员账号（仅课程演示环境）。

    幂等：账号已存在时不做任何改动，避免覆盖组员后来改过的密码。
    """
    User = apps.get_model("auth", "User")
    if User.objects.filter(username=DEMO_USERNAME).exists():
        return
    User.objects.create(
        username=DEMO_USERNAME,
        email=DEMO_EMAIL,
        password=make_password(DEMO_PASSWORD),
        is_staff=True,
        is_superuser=True,
        is_active=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(seed_demo_admin, migrations.RunPython.noop),
    ]
