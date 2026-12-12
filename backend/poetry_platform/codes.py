"""统一业务码（SPEC §4.3）与 HTTP 状态常量。

SPEC §4.3「错误码（已确认，不补全）」规定业务码为五位数：

| 场景 | HTTP | code |
| --- | --- | --- |
| 参数校验失败 | 400 | 40001 |
| 未登录 / token 失效 | 401 | 40101 |
| 无权限 | 403 | 40301 |
| 资源不存在 | 404 | 40401 |
| 服务器异常 | 500 | 50001 |
| AI 服务不可用 | 503 | 50301 |

放在 `poetry_platform/` 下而不是某个 app 里，因为 review / poets / favorites / ai
四个 app 都要用同一套码；放任一 app 内都会让其他 app 反向依赖该模块。

用法：

    from poetry_platform.codes import CODE_NOT_FOUND, HTTP_404
    return _ok(message='诗词不存在', code=CODE_NOT_FOUND, status_code=HTTP_404)
"""

# --- 业务码（响应体里的 code 字段）---
CODE_OK = 0
CODE_BAD_REQUEST = 40001        # 参数校验失败
CODE_UNAUTHORIZED = 40101       # 未登录 / token 失效
CODE_FORBIDDEN = 40301          # 无权限
CODE_NOT_FOUND = 40401          # 资源不存在
CODE_SERVER_ERROR = 50001       # 服务器异常
CODE_AI_UNAVAILABLE = 50301     # AI 服务不可用（Key 缺失 / 上游超时 / 上游报错）

# --- HTTP 状态码（响应体之外的状态行）---
HTTP_200 = 200
HTTP_400 = 400
HTTP_401 = 401
HTTP_403 = 403
HTTP_404 = 404
HTTP_429 = 429
HTTP_500 = 500
HTTP_503 = 503
