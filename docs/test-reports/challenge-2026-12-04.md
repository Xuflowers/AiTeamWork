# M3-1 关卡列表（票 #24）— 测试证据

- 执行时间：2026-12-04 15:55（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（/api/v1/levels）

## 1. 接口测试

命令：.venv\Scripts\python.exe manage.py test challenge --noinput -v 2

`	ext
Found 8 test(s).
System check identified no issues (0 silenced).
test_level_count_is_poem_total_divided_by_five ... ok
test_level_entry_exposes_full_card_fields ... ok
test_level_list_is_empty_when_poem_library_is_empty ... ok
test_level_list_requires_authentication ... ok
test_passed_is_derived_from_score_not_stored_flag ... ok
test_passed_level_is_flagged ... ok
test_response_carries_pass_score_and_question_count ... ok
test_unattempted_level_shows_zero_best_score ... ok
----------------------------------------------------------------------
Ran 8 tests in 3.131s

OK
Destroying test database for alias 'default' ('test_poetry_platform')...
`

## 2. 完整回归

命令：.venv\Scripts\python.exe manage.py test --noinput

`	ext
Ran 51 tests in 21.235s

OK
Destroying test database for alias 'default'...
`

## 3. 前端构建

命令：
pm run build

`	ext
dist/assets/ChallengeList-BxPaeBMw.css                 1.37 kB | gzip:   0.51 kB
dist/assets/ChallengeList-Bo2JBtip.js                  2.00 kB | gzip:   1.18 kB
✓ built in 5.88s
`

构建同时报出 (!) Some chunks are larger than 500 kB —— 指向 index-*.js
（Element Plus 全量引入），与本票改动无关。

## 4. 真实接口验证

`	ext
GET /api/v1/levels  （无令牌）
→ 401，code=40101

GET /api/v1/levels  （Bearer token，诗词库 11 首）
→ code=0, total=2, pass_score=60
   level_index=0  第 1 关  passed=False  best=0
   level_index=1  第 2 关  passed=False  best=0
   条目字段：attempted, best_score, difficulty, level_index, max_score, name, passed, question_count

GET /api/v1/levels/  （带尾斜杠）
→ 301 重定向到 /api/v1/levels（Django APPEND_SLASH），契约路径为无斜杠形式
`

## 覆盖的验收标准

- [x] 闯关记录表含用户标识、关卡序号、最高分、满分、是否通关、创建与更新时间；用户标识 + 关卡序号唯一
- [x] 关卡列表接口返回关卡数组、总关卡数、每关题数、通关线，仅需登录令牌
- [x] 关卡条目含序号、名称、难度、题数、满分、最高分、是否通关、是否已作答
- [x] 11 首 → 2 关；0 首 → 0 关且正常响应
- [x] 已通关关卡 passed 为真（由最高分 ≥ 60 推导，不采信库内 passed 列）
- [x] 未作答关卡 est_score 为 0、ttempted 为假
- [x] 未登录返回 401 与 40101
- [x] 前端替换占位文案，渲染关卡卡片网格
- [x] 关卡数为 0 时显示「暂无可用关卡」空状态；请求失败显示独立错误提示
- [x] 颜色引用主题令牌，无硬编码十六进制色值
