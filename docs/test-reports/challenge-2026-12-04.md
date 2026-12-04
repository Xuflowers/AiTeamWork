# M3-1 关卡列表（票 #24）— 测试证据

- 执行时间：2026-12-04 14:35（Asia/Shanghai）
- 命令：`.venv\Scripts\python.exe manage.py test challenge --noinput -v 2`
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（`/api/v1/levels/`）
- 结果：5 个用例通过，0 失败，0 错误

## 单元/接口测试

```text
Found 5 test(s).
System check identified no issues (0 silenced).
test_level_count_is_poem_total_divided_by_five (challenge.tests.LevelListTests.test_level_count_is_poem_total_divided_by_five)
11 首诗词 → 2 关（不足 5 首的余数不成关）。 ... ok
test_level_entry_exposes_full_card_fields (challenge.tests.LevelListTests.test_level_entry_exposes_full_card_fields)
关卡条目含序号、名称、难度、题数、满分与通关线。 ... ok
test_level_list_is_empty_when_poem_library_is_empty (challenge.tests.LevelListTests.test_level_list_is_empty_when_poem_library_is_empty)
诗词库为空 → 0 关，接口仍正常响应。 ... ok
test_level_list_requires_authentication (challenge.tests.LevelListTests.test_level_list_requires_authentication)
未登录 → 401 与错误码 40101。 ... ok
test_unattempted_level_shows_zero_best_score (challenge.tests.LevelListTests.test_unattempted_level_shows_zero_best_score)
未作答关卡：最高分 0，attempted 与 passed 均为假。 ... ok
----------------------------------------------------------------------
Ran 5 tests in 1.952s

OK
```

## 真实接口验证

启动开发服务器后，用真实 HTTP 请求验证（诗词库 11 首）：

```text
GET /api/v1/levels/  （无令牌）
→ HTTP 401，code=40101

POST /api/v1/auth/register  {"username":"m3_tester",...}
→ 注册成功

POST /api/v1/auth/login  {"username":"m3_tester","password":"test123456"}
→ code=0，role=USER，返回 JWT

GET /api/v1/levels/  （Authorization: Bearer <token>）
→ code=0, total=2
   level_index=0  第 1 关  difficulty=1  questions=5  best=0  passed=False  attempted=False
   level_index=1  第 2 关  difficulty=1  questions=5  best=0  passed=False  attempted=False
```

## 前端渲染验证

用无头浏览器加载 `/challenge` 页面并检查 DOM：

```text
页面含「闯关模式」标题：True
页含关卡卡片（level-card）：True
渲染出的关卡名：['第 1 关', '第 2 关']
渲染出的最高分：['0', '0']
```

同时确认 `npm run build` 通过，`ChallengeList` 正常产出 chunk。

## 覆盖的验收标准

- [x] 闯关记录表：用户标识 + 关卡序号唯一
- [x] 关卡列表接口返回关卡数组、总关卡数、每关题数、通关线，仅需登录令牌
- [x] 关卡条目含序号、名称、难度、题数、满分、最高分、是否通关、是否已作答
- [x] 11 首 → 2 关；0 首 → 0 关且正常响应
- [x] 未作答关卡 `best_score` 为 0、`attempted` 为假
- [x] 未登录返回 401 与 40101
- [x] 前端替换占位文案，渲染关卡卡片网格
- [x] 关卡数为 0 时显示「暂无可用关卡」空状态
- [x] 颜色引用主题令牌，无硬编码十六进制色值