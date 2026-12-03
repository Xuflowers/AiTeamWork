"""JWT 认证中间件骨架 — M1 负责人 shangfendaji 实现

spec 参考：docs/技术规范.md §4.1 鉴权 + G10/G11
"""
from rest_framework.authentication import BaseAuthentication


class JWTAuthentication(BaseAuthentication):
    """JWT Bearer Token 认证

    骨架占位：shangfendaji 在 M1 开发中补全
    - 从 Authorization: Bearer <token> 解析 JWT
    - 校验签名、过期时间、黑名单（G11）
    - 从 payload 中提取 user_id / role
    - 返回 (user, token) 或 None
    """

    def authenticate(self, request):
        # TODO: shangfendaji 实现 M1 时补全
        return None
