"""users app 视图 — M1 登录/注册 + M5 管理员。"""
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .responses import ok
from .serializers import RegisterSerializer, UserSerializer


class RegisterView(APIView):
    """#1 注册。"""

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return ok(UserSerializer(user).data, message="注册成功", status_code=201)
