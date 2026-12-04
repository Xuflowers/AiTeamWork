# M3-3 提交判分（票 #26）— 测试证据

- 执行时间：2026-12-04 23:52（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（POST /api/v1/challenge/{levelIndex}/submit）

## 1. 接口测试

命令：.venv\Scripts\python.exe manage.py test challenge --noinput -v 2

输出尾部：

    Ran 34 tests in 13.400s

    OK

新增/相关的用例：

    test_all_correct_scores_full_marks_and_passes
    test_all_wrong_scores_zero_and_fails
    test_exactly_sixty_points_passes
    test_two_correct_scores_forty_and_does_not_pass
    test_response_carries_per_question_details
    test_wrong_answer_exposes_correct_answer_and_analysis
    test_only_best_score_is_kept
    test_equal_score_does_not_overwrite
    test_better_score_overwrites_record
    test_first_attempt_creates_record
    test_empty_answers_returns_40001
    test_missing_question_id_returns_40001
    test_missing_answer_returns_40001
    test_out_of_range_level_returns_40401
    test_requires_authentication
    test_fill_answer_tolerates_punctuation_and_spaces
    test_arrange_answer_tolerates_punctuation_and_spaces
    test_choice_answer_ignores_case_and_spaces

## 2. 完整回归

命令：.venv\Scripts\python.exe manage.py test --noinput

    Ran 77 tests in 31.457s

    OK

## 3. 前端构建

命令：
pm run build

    dist/assets/ChallengePlay-CHwTa-cy.css        5.62 kB | gzip:   1.30 kB
    dist/assets/ChallengePlay-B9eJLzoN.js         8.28 kB | gzip:   3.45 kB
    built in 5.86s

## 4. 真实接口验证

### 全对提交

    POST /api/v1/challenge/0/submit  （全对作答）
    code=0
    score=100  passed=True  correct_count=5
    best_score=100  best_updated=True
    details=5
    每道题 correct=True, points=20，均带 correct_answer 与 analysis

### 低分不覆盖最高分

    先提交全对 → best=100
    再提交全错 → http=200, score=0, best=100, best_updated=False, passed=False
    数据库记录仍为 score=100, passed=True

### 参数校验与边界

    空 answers            → http=400, code=40001
    缺 question_id        → http=400, code=40001
    缺 answer             → http=400, code=40001
    关卡越界 /99          → http=404, code=40401

## 5. 前端端到端验证

在无头浏览器中完整走通「进入关卡 → 逐题作答 → 提交 → 结果页」流程，
用脚本驱动五种题型组件（选项点击、判断二选一、填空输入、匹配下拉、排序点选）。

    iframe loaded
    question card rendered
    Q1 type=匹配题
    Q2 type=判断题
    Q3 type=填空题
    Q4 type=选择题
    Q5 type=排序题
    footer buttons: [上一题,提交]
    clicked submit
    result card rendered

结果页实际渲染内容（本次故意混答，验证部分正确场景）：

    得分 40 · 继续努力 · 答对 2 / 5 题 · 通关线 60 分 · 历史最高 100 分

    第 1 题 · 匹配题   答错 +0   你的答案 / 正确答案 / 解析 均已展示
    第 2 题 · 判断题   答对 +20
    第 3 题 · 填空题   答错 +0   正确答案与解析已展示
    第 4 题 · 选择题   答对 +20
    第 5 题 · 排序题   答错 +0   正确顺序已展示
    底部按钮：返回关卡列表 / 再闯一次

该次提交 40 分未覆盖之前的历史最高 100 分，验证最高分保留逻辑在真实 UI 流程中生效。

## 覆盖的验收标准

- [x] 提交接口接收作答列表，返回得分、满分、通关线、是否通关、答对题数、历史最高分、最高分是否被更新
- [x] 每题 20 分，答错不得分不扣分；全对得 100 分
- [x] 恰好 60 分（答对 3 题）判定通关，测试中断言
- [x] 逐题明细含题目标识、题型、题干、我的答案、正确答案、是否正确、解析、本题得分
- [x] 答错的题同时返回正确答案与解析，二者均非空
- [x] 新成绩低于或等于历史最高分时不覆盖，best_updated 为假（含「等于」的独立用例）
- [x] 新成绩高于历史最高分时更新记录，best_updated 为真，数据库同步
- [x] 空作答、缺题目标识、缺答案返回 400 与 40001
- [x] 填空题与排序题带中英文标点或多余空白仍判对；选择题与判断题忽略大小写与首尾空白
- [x] 前端结果页展示得分、通关结论、答对题数、通关线、历史最高分
- [x] 结果页逐题展示我的答案；答错项展示正确答案与解析；对错有颜色区分
- [x] 结果页提供「再闯一次」与「返回关卡列表」
- [x] 提交前若仍有未作答题，前端提示未答题数并阻止提交（匹配题需全部配对、排序题需全部排完）
