# M3-2 五种题型出题与答题交互（票 #25）— 测试证据

- 执行时间：2026-12-04 22:14（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（/api/v1/challenge/{levelIndex}）

## 1. 接口测试

命令：.venv\Scripts\python.exe manage.py test challenge --noinput -v 2

`	ext
Found 16 test(s).
System check identified no issues (0 silenced).
test_level_count_is_poem_total_divided_by_five ... ok
test_level_entry_exposes_full_card_fields ... ok
test_level_list_is_empty_when_poem_library_is_empty ... ok
test_level_list_requires_authentication ... ok
test_passed_is_derived_from_score_not_stored_flag ... ok
test_passed_level_is_flagged ... ok
test_response_carries_pass_score_and_question_count ... ok
test_unattempted_level_shows_zero_best_score ... ok
test_answers_and_analysis_are_not_leaked ... ok
test_level_carries_meta_fields ... ok
test_level_is_reproducible ... ok
test_out_of_range_level_returns_40401 ... ok
test_question_payload_fields ... ok
test_question_types_are_five_distinct_kinds ... ok
test_requires_authentication ... ok
test_returns_five_questions ... ok
----------------------------------------------------------------------
Ran 16 tests in 9.190s

OK
`

## 2. 完整回归

命令：.venv\Scripts\python.exe manage.py test --noinput

`	ext
Ran 59 tests in 36.089s

OK
`

## 3. 前端构建

命令：
pm run build

`	ext
dist/assets/ChallengePlay-Fg8V6S_b.css        3.75 kB | gzip:   1.01 kB
dist/assets/ChallengePlay-B04xR1vE.js         5.61 kB | gzip:   2.39 kB
✓ built in 8.75s
`

## 4. 真实接口验证

`	ext
GET /api/v1/challenge/0  （Bearer token，诗词库 11 首）
→ code=0
   level_index=0  第 1 关  difficulty=1
   max_score=100  pass_score=60  points_per_question=20
   best_score=0  passed=False
   questions=5
     [match]   将下列诗词与其作者正确连线。   qid=19:match
     [judge]   判断：「好雨知时节」出自《春夜喜雨》。  qid=22:judge
     [fill]    补全诗句：好雨知____          qid=16:fill
     [choice]  「金樽清酒斗十千」出自下列哪一首诗词？  qid=20:choice
     [arrange] 把《静夜思》的句子按正确顺序排列。  qid=12:arrange
   每道题 has answer=False, has analysis=False

连续两次请求同一关：
→ 题目标识与顺序完全一致：['19:match', '22:judge', '16:fill', '20:choice', '12:arrange']
→ 题型：['match', 'judge', 'fill', 'choice', 'arrange']，去重后 5 种

GET /api/v1/challenge/99  （越界）
→ HTTP 404，code=40401，message=「关卡不存在：共 2 关」
`

## 5. 前端渲染验证

用无头浏览器加载 /challenge/0 并检查 DOM：

`	ext
question-card: True
level-bar: True
nav-dot: 5 个
上一题 / 下一题 按钮: True
历史最高: True
进度: True
题干渲染: 「将下列诗词与其作者正确连线。」
匹配题行: 4 行（每行一个下拉选择作者）
题型标签: 匹配题
`

## 覆盖的验收标准

- [x] 出题接口按关卡序号返回 5 道题，每题含题目标识、题型、中文标签、题干与选项／辅助载荷
- [x] 每关 5 题题型互不重复，五种题型各出现一次
- [x] 出题响应中不含答案字段与解析字段
- [x] 同一关连续两次请求，题目标识与顺序完全一致
- [x] 关卡序号越界返回 404 与 40401；前端显示「关卡不存在或题库数据不足」而非崩溃
- [x] 关卡详情返回序号、名称、难度、满分、通关线、每题分值、历史最高分与是否通关
- [x] 前端新增答题页路由 /challenge/:levelIndex，关卡卡片点击可进入
- [x] 答题页为单题卡片布局、居中限宽 680px，答题状态不加 hover 上浮
- [x] 选择题选中态赭石描边 + 浅赭底；判断题两个选项并排；填空题输入框；匹配题下拉选作者；排序题已选区与剩余池分离且可移除
- [x] 题号导航标出已作答与当前题；上一题／下一题在首尾禁用
- [x] 颜色引用主题令牌，无硬编码十六进制色值
