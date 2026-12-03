"""users app 视图 — M1 登录/注册 + M5 管理员。"""
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from .authentication import generate_token
from .responses import ok
from .serializers import LoginSerializer, RegisterSerializer, UserSerializer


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
