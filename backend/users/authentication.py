"""JWT 令牌生成与认证。

G10（过期）在 settings.JWT_EXPIRE_HOURS 中配置；G11（黑名单）本期不建，
账号禁用通过实时查库校验实现等效的即时失效（见 SPEC「Further Notes」）。
"""
import datetime

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import authentication, exceptions


def generate_token(user):
    """为已登录账号签发 JWT。"""
    profile = getattr(user, "profile", None)
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "user_id": user.pk,
        "username": user.get_username(),
        "role": profile.role if profile else "USER",
        "iat": now,
        "exp": now + datetime.timedelta(hours=settings.JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


class JWTAuthentication(authentication.BaseAuthentication):
    """从 ``Authorization: Bearer <token>`` 解析并校验令牌。"""

    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = authentication.get_authorization_header(request).split()
        if not auth_header:
            return None
        if auth_header[0].lower() != self.keyword.lower().encode():
            return None
        if len(auth_header) == 1:
            raise exceptions.AuthenticationFailed("令牌格式错误")
        if len(auth_header) > 2:
            raise exceptions.AuthenticationFailed("令牌格式错误")

        token = auth_header[1].decode("utf-8", errors="ignore")
        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
            )
        except jwt.ExpiredSignatureError:
            raise exceptions.AuthenticationFailed("登录已过期，请重新登录")
        except jwt.InvalidTokenError:
            raise exceptions.AuthenticationFailed("无效的令牌")

        User = get_user_model()
        try:
            user = User.objects.select_related("profile").get(pk=payload.get("user_id"))
        except (User.DoesNotExist, ValueError, TypeError):
            raise exceptions.AuthenticationFailed("用户不存在")

        profile = getattr(user, "profile", None)
        if profile is None:
            raise exceptions.AuthenticationFailed("用户资料缺失")
        if not user.is_active or profile.status == "DISABLED":
            raise exceptions.AuthenticationFailed("账号已禁用")

        return (user, token)

    def authenticate_header(self, request):
        return self.keyword
