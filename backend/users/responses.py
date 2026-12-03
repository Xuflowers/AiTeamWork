"""统一响应体与全局异常处理。

SPEC §4.1 / §4.3：
- 成功：``{code: 0, message, data}``
- 失败：``{code, message, data: null}``，错误码 40001/40101/40301/40401/50001
"""
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


def ok(data=None, message="ok", status_code=200):
    """成功响应。"""
    return Response({"code": 0, "message": message, "data": data}, status=status_code)


def _first_message(detail):
    """从 DRF 嵌套错误结构里取第一条可读信息，逐字段拼接。"""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, (list, tuple)):
        return "；".join(_first_message(item) for item in detail if item)
    if isinstance(detail, dict):
        parts = []
        for key, value in detail.items():
            inner = _first_message(value)
            parts.append(f"{key}: {inner}" if inner else key)
        return "；".join(parts)
    return "请求失败"


def api_exception_handler(exc, context):
    """统一包装 DRF 异常为 SPEC §4.3 错误体。"""
    response = drf_exception_handler(exc, context)

    if response is None:
        return Response(
            {"code": 50001, "message": "服务器异常，请稍后重试", "data": None},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, exceptions.ValidationError):
        code = 40001
    elif isinstance(exc, (exceptions.NotAuthenticated, exceptions.AuthenticationFailed)):
        code = 40101
    elif isinstance(exc, exceptions.PermissionDenied):
        code = 40301
    elif isinstance(exc, (exceptions.NotFound, Http404)):
        code = 40401
    else:
        code = 50001

    detail = getattr(exc, "detail", None)
    message = _first_message(detail) if detail is not None else str(exc)
    return Response(
        {"code": code, "message": message, "data": None},
        status=response.status_code,
    )
