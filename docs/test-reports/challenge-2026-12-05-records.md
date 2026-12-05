# M3-4 我的闯关成绩与最高分回填（票 #27）— 测试证据

- 执行时间：2026-12-05 15:16（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（/api/v1/challenge/records、/api/v1/levels）

## 1. 接口测试

命令：.venv\Scripts\python.exe manage.py test challenge --noinput -v 2

输出尾部：

    Ran 43 tests in 17.111s

    OK

本票新增的用例：

    test_empty_records_returns_zeroed_summary
    test_record_entry_fields
    test_summary_counts_passed_and_best
    test_records_sorted_by_level_index
    test_only_current_user_records_are_returned
    test_requires_authentication
    test_level_list_backfills_real_best_score
    test_attempted_but_failed_level_is_distinguishable
    test_untouched_level_stays_unattempted

## 2. 完整回归

命令：.venv\Scripts\python.exe manage.py test --noinput

    Ran 86 tests in 35.527s

    OK

## 3. 前端构建

命令：
pm run build

    dist/assets/ChallengeList-C-Fw4MNg.css        1.87 kB | gzip:   0.60 kB
    dist/assets/ChallengeList-CdLzoBTy.css        2.84 kB | gzip:   1.47 kB
    built in 5.97s

## 4. 真实接口验证

### 成绩接口

    GET /api/v1/challenge/records  （Bearer token）
    code=0
    total=1  passed_count=1  best_score=100
      level=0 score=100/100 passed=True created=2026-12-04T23:11:58

### 关卡列表回填

    GET /api/v1/levels
    level=0 best=100 passed=True  attempted=True
    level=1 best=0   passed=False attempted=False

（第二关在插入一条 40 分记录后变为 best=40、attempted=True、passed=False）

### 未登录

    GET /api/v1/challenge/records  （无令牌）
    http=401, code=40101

### 跨用户隔离

    新注册用户 iso_tester 请求 /challenge/records
    total=0  passed=0  best=0
    其 /levels 中 level0 的 best=0, attempted=False

    说明他人记录不可见，关卡列表也不回填他人的分数。

## 5. 前端渲染验证

用无头浏览器加载 /challenge 并检查 DOM（已剥离 style/script）：

仅一条 100 分记录时：

    summary items: 已挑战 1 关 / 已通关 1 关 / 最高分 100
    tag texts: ['已通关']
    score values: ['100', '0']
    level names: ['第 1 关', '第 2 关']

追加一条 40 分记录后：

    tag texts: ['已通关', '未通关']
    score values: ['100', '40']
    summary items: 已挑战 2 关 / 已通关 1 关 / 最高分 100

「已通关」与「未通关」两种标记同时正确渲染，真实分数回填取代了此前的占位 0。

## 覆盖的验收标准

- [x] 成绩接口返回记录数组、总记录数、已通关关卡数、最高分
- [x] 记录条目含关卡序号、分数、满分、是否通关、创建时间、更新时间，按关卡序号升序排列
- [x] 无任何记录时返回空数组、总数 0、最高分 0，接口正常响应
- [x] 只返回当前登录用户的记录，他人记录不可见
- [x] 未登录请求返回 401 与 40101
- [x] 关卡列表接口回填真实历史最高分与是否通关
- [x] 前端关卡列表对已通关显示「已通关」、对挑战过但未通关显示「未通关」
- [x] 关卡卡片展示真实历史最高分，已通关的最高分用松绿区分
- [x] 前端颜色引用主题令牌，无硬编码十六进制色值
