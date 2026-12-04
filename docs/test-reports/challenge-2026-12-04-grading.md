# M3-3 提交判分（票 #26）— 测试证据

- 执行时间：2026-12-04 23:20（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（POST /api/v1/challenge/{levelIndex}/submit）

## 1. 接口测试

命令：.venv\Scripts\python.exe manage.py test challenge --noinput -v 2

`	ext
Found 33 test(s).
System check identified no issues (0 silenced).
...
test_all_correct_scores_full_marks_and_passes ... ok
test_all_wrong_scores_zero_and_fails ... ok
test_arrange_answer_tolerates_punctuation_and_spaces ... ok
test_better_score_overwrites_record ... ok
test_choice_answer_ignores_case_and_spaces ... ok
test_empty_answers_returns_40001 ... ok
test_exactly_sixty_points_passes ... ok
test_fifty_nine_points_does_not_pass ... ok
test_fill_answer_tolerates_punctuation_and_spaces ... ok
test_first_attempt_creates_record ... ok
test_missing_answer_returns_40001 ... ok
test_missing_question_id_returns_40001 ... ok
test_only_best_score_is_kept ... ok
test_out_of_range_level_returns_40401 ... ok
test_requires_authentication ... ok
test_response_carries_per_question_details ... ok
test_wrong_answer_exposes_correct_answer_and_analysis ... ok
----------------------------------------------------------------------
Ran 33 tests in 12.968s

OK
`

## 2. 完整回归

命令：.venv\Scripts\python.exe manage.py test --noinput

`	ext
Ran 76 tests in 30.979s

OK
`

## 3. 前端构建

命令：
pm run build

`	ext
dist/assets/ChallengePlay-CVAY7EQI.css        5.63 kB | gzip:   1.30 kB
dist/assets/ChallengePlay-CYeh71rP.js         7.97 kB | gzip:   3.34 kB
✓ built in 6.02s
`

## 4. 真实接口验证

### 全对提交

`	ext
POST /api/v1/challenge/0/submit  （全对作答）
→ code=0
   score=100  passed=True  correct_count=5
   best_score=100  best_updated=True
   details=5
   每道题 correct=True, points=20，均带 correct_answer 与 analysis
`

### 低分不覆盖最高分

`	ext
先提交全对 → best=100
再提交全错 → http=200, score=0, best=100, best_updated=False, passed=False
数据库记录仍为 score=100, passed=True
`

### 参数校验与边界

`	ext
空 answers            → http=400, code=40001
缺 question_id        → http=400, code=40001
缺 answer             → http=400, code=40001
关卡越界 /99          → http=404, code=40401
`

## 5. 前端端到端验证

在无头浏览器中完整走通「进入关卡 → 逐题作答 → 提交 → 结果页」流程（自动化脚本驱动 5 种题型组件）。

`	ext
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
`

结果页实际渲染内容（本次故意混答，验证部分正确场景）：

`	ext
得分 40 · 继续努力 · 答对 2 / 5 题 · 通关线 60 分 · 历史最高 100 分

第 1 题 · 匹配题   答错 +0   你的答案 / 正确答案 / 解析 均已展示
第 2 题 · 判断题   答对 +20
第 3 题 · 填空题   答错 +0   正确答案「时节」与解析已展示
第 4 题 · 选择题   答对 +20
第 5 题 · 排序题   答错 +0   正确顺序已展示
底部按钮：返回关卡列表 / 再闯一次
`

该次提交 40 分**未覆盖**之前的历史最高 100 分，同时验证了最高分保留逻辑在真实 UI 流程中生效。

## 覆盖的验收标准

- [x] 提交接口接收作答列表，返回得分、满分、通关线、是否通关、答对题数、历史最高分、最高分是否被更新
- [x] 每题 20 分，答错不得分不扣分；全对得 100 分
- [x] 恰好 60 分（答对 3 题）判定通关，测试中断言
- [x] 逐题明细含题目标识、题型、题干、我的答案、正确答案、是否正确、解析、本题得分
- [x] 答错的题同时返回正确答案与解析，二者均非空
- [x] 新成绩 ≤ 历史最高分时不覆盖，est_updated 为假
- [x] 新成绩 > 历史最高分时更新记录，est_updated 为真，数据库同步
- [x] 空作答、缺题目标识、缺答案返回 400 与 40001
- [x] 填空题与排序题带中英文标点或多余空白仍判对；选择题与判断题忽略大小写与首尾空白
- [x] 前端结果页展示得分、通关结论、答对题数、通关线、历史最高分
- [x] 结果页逐题展示我的答案；答错项展示正确答案与解析；对错有颜色区分
- [x] 结果页提供「再闯一次」与「返回关卡列表」
- [x] 提交前若仍有未作答题，前端提示未答题数并阻止提交
