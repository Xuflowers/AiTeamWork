"""M1/M5 权限：按资料里的角色判定管理员。"""
from rest_framework.permissions import BasePermission


class IsAdminRole(BasePermission):
    """仅 role=ADMIN 且状态正常的账号可访问。"""

    message = "无权限，需要管理员账号"

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        profile = getattr(user, "profile", None)
        if profile is None:
            return False
        return profile.role == profile.ROLE_ADMIN and profile.status == profile.STATUS_ACTIVE
