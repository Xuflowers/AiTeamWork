"""users app 视图 — M1 登录/注册 + M5 管理员。"""
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import exceptions
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from .authentication import generate_token
from .permissions import IsAdminRole
from .responses import ok
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserSerializer,
    UserStatusSerializer,
)

User = get_user_model()


class RegisterView(APIView):
    """#1 注册。"""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return ok(UserSerializer(user).data, message="注册成功", status_code=201)


class LoginView(APIView):
    """#2 登录。"""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return ok(
            {"token": generate_token(user), "user": UserSerializer(user).data},
            message="登录成功",
        )


class LogoutView(APIView):
    """#3 登出。无状态 JWT，前端清 token；服务端保留黑名单扩展点（G11）。"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        return ok(None, message="已退出登录")


class AdminUserListView(APIView):
    """#19 管理员查看用户列表（分页）。"""

    permission_classes = [IsAdminRole]

    def get(self, request):
        try:
            page = int(request.query_params.get("page", 1))
            size = int(request.query_params.get("size", 20))
        except (TypeError, ValueError):
            raise exceptions.ValidationError({"pagination": "page/size 必须为正整数"})
        if page < 1 or size < 1:
            raise exceptions.ValidationError({"pagination": "page/size 必须为正整数"})
        size = min(size, 100)

        queryset = User.objects.select_related("profile").order_by("-date_joined")
        total = queryset.count()
        items = queryset[(page - 1) * size : page * size]
        return ok({"list": UserSerializer(items, many=True).data, "total": total})


class AdminUserStatusView(APIView):
    """#20 管理员禁用/启用用户。"""

    permission_classes = [IsAdminRole]

    def patch(self, request, pk):
        user = get_object_or_404(User.objects.select_related("profile"), pk=pk)
        serializer = UserStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if user == request.user:
            raise exceptions.PermissionDenied("不能修改自己的账号状态")

        profile = getattr(user, "profile", None)
        if profile is None:
            raise exceptions.NotFound("用户资料不存在")

        profile.status = serializer.validated_data["status"]
        profile.save(update_fields=["status"])
        return ok(UserSerializer(user).data, message="状态已更新")
