# M3-4 我的闯关成绩与最高分回填（票 #27）— 测试证据

- 执行时间：2026-12-05 15:52（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（/api/v1/challenge/records、/api/v1/levels）

## 1. 接口测试

命令：.venv\Scripts\python.exe manage.py test challenge --noinput -v 2

    Ran 42 tests in 16.640s

    OK

本票相关用例：

    test_empty_records_returns_zeroed_summary
    test_record_entry_fields
    test_summary_counts_passed_and_best
    test_records_sorted_by_level_index
    test_only_current_user_records_are_returned
    test_passed_is_derived_from_score_not_stored_flag
    test_requires_authentication
    test_attempted_but_failed_level_is_distinguishable

## 2. 完整回归

命令：.venv\Scripts\python.exe manage.py test --noinput

    Ran 85 tests in 34.910s

    OK

## 3. 前端构建

命令：
pm run build

    dist/assets/ChallengeRecords-AI-MDLvD.css      1.26 kB | gzip:   0.46 kB
    dist/assets/ChallengeList-DmwPuFrJ.css         2.05 kB | gzip:   0.65 kB
    dist/assets/ChallengeList-CjE1S5pZ.js          3.01 kB | gzip:   1.56 kB
    dist/assets/ChallengeRecords-Chx4DD2u.js       3.39 kB | gzip:   1.57 kB
    built in 5.62s

## 4. 真实接口验证

    GET /api/v1/challenge/records  （Bearer token）
    code=0
    total=2  passed_count=1  best_score=100
      level=0 score=100/100 passed=True  created=2026-12-04T23:11:58.370484+08:00
      level=1 score=40/100  passed=False created=2026-12-05T15:14:41.818309+08:00

时间戳为 ISO 8601 带 +08:00 偏移（USE_TZ=True + TIME_ZONE=Asia/Shanghai）。

    未登录 GET /api/v1/challenge/records
    http=401, code=40101

    新用户 iso_tester
    total=0  passed_count=0  best_score=0
    其 /levels 中 level0 best=0, attempted=False（他人记录不可见，也不回填）

## 5. 前端渲染验证

用无头浏览器加载 /challenge/records 并检查 DOM（已剥离 style/script）：

    has stat-card: True
    stat values: ['2', '1', '100']     （已挑战 2 / 已通关 1 / 最高分 100）
    行渲染: 第 1 关、第 2 关
    tags: ['已通关', '未通关']
    scores: ['100 / 100', '40 / 100']

成绩明细页正确展示每关分数与通关状态，两种标记同时出现。

关卡列表页（/challenge）另验证：汇总条显示「已挑战 2 关 / 已通关 1 关 / 最高分 100」，
关卡卡片回填真实最高分并区分已通关/未通关。

## 覆盖的验收标准

- [x] 成绩接口返回记录数组、总记录数、已通关关卡数、最高分
- [x] 记录条目含关卡序号、分数、满分、是否通关、创建时间、更新时间，按关卡序号升序
- [x] 无任何记录时返回空数组、总数 0、最高分 0，接口正常响应
- [x] 只返回当前登录用户的记录，他人记录不可见
- [x] 未登录请求返回 401 与 40101
- [x] 关卡列表接口回填真实历史最高分与是否通关
- [x] 前端关卡列表对已通关显示「已通关」、对挑战过但未通关显示「未通关」
- [x] 前端关卡卡片展示真实历史最高分，已通关的最高分用松绿区分
- [x] 前端颜色引用主题令牌，无硬编码十六进制色值
- [x] 「我的闯关成绩」明细页：逐关展示分数、通关状态、首次记录与最后作答时间，并可跳回重闯
