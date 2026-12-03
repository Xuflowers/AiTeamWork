from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """在管理后台查看并修改账号的角色与状态。"""

    list_display = ("user", "role", "status", "created_at")
    list_filter = ("role", "status")
    search_fields = ("user__username",)
    list_select_related = ("user",)
    ordering = ("-created_at",)
