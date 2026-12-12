# T2.6 闯关结果页 AI 讲解（v1.5）— 测试证据

- 执行时间：2026-12-11 14:25（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 负责人：willow-yo
- 分支：`feature/ai-challenge-explain`
- 接缝：HTTP API 边界（`POST /api/v1/challenge/{levelIndex}/submit`）+ 浏览器端到端

## 1. 为什么顺手改了后端

结果页要按题调 `POST /api/v1/explain`，而该接口需要 `poem_id`。但 `#11` 的逐题明细里
**原本没有 `poem_id`**，SPEC 又明确写着 `question_id` 的格式「对前端不透明」——
不能让前端从 `question_id` 里反解诗词 id。

因此在本 PR 内给 `details[]` 补了 `poem_id`（`challenge/` 是我的模块，改动在自有边界内）：

- `backend/challenge/services.py`：`grade_level()` 的 details 增加 `poem_id`
- `backend/challenge/serializers.py`：`GradedDetailSerializer` 增加该字段
- `docs/技术规范.md` §4.2 #11：字段表与响应示例补 `poem_id`

## 2. 接口测试

命令：`.venv\Scripts\python.exe manage.py test challenge --noinput`

```text
Ran 50 tests in 20.105s

OK
```

新增 2 个用例：

```text
test_details_carry_poem_id_for_ai_explain      ... ok
test_poem_id_matches_question_id_poem_part     ... ok
```

## 3. 完整回归

```text
Ran 188 tests in 59.126s

OK
```

## 4. 前端构建

```text
dist/assets/ChallengePlay-BwgK_F5o.css         7.41 kB | gzip:   1.58 kB
dist/assets/ChallengePlay-DhSmuCis.js         10.25 kB | gzip:   4.19 kB
built in 11.67s
```

## 5. 真实接口验证（本机未配 AI_API_KEY）

```text
GET  /api/v1/challenge/0            -> HTTP 200, questions=5
POST /api/v1/challenge/0/submit     -> HTTP 200, score=0
details count = 5
  qid=468:arrange    poem_id=468  type=arrange  correct=False
  qid=471:choice     poem_id=471  type=choice   correct=False
  qid=465:match      poem_id=465  type=match    correct=False
  qid=469:judge      poem_id=469  type=judge    correct=False
  qid=461:fill       poem_id=461  type=fill     correct=False

POST /api/v1/explain (poem_id=468, type=arrange) -> HTTP 503, code=50301
```

`poem_id` 与 `question_id` 前缀一致，五题各不相同。`/explain` 在无 Key 时正确降级为
`503` + `50301`，不是 500。

> 注：首次验证时 `/explain` 返回 500，排查后是**本地库缺 `ai_explanations` 表**
> （组长合入的 `ai.0001_initial` 迁移未在本地执行），`manage.py migrate` 后恢复正常。
> 属本地环境问题，非代码缺陷。

## 6. 浏览器端到端验证

无头浏览器脚本驱动完整链路：进入关卡 → 逐题作答（含匹配题 4 个下拉全部选上）→ 提交 →
结果页 → 点「AI 讲解这道题」→ 弹窗。

```text
loaded
q0 排序题 dots=10000
q1 选择题 dots=11000
  match picked=4/4
q2 匹配题 dots=11100
q3 判断题 dots=11110
q4 填空题 dots=11111
clicked submit
result card: true
explain buttons: 3
dialog: true
error: AI 讲解暂时不可用，请稍后再试
bodyLen: 0
```

验证到的行为：

| 项 | 结果 |
| --- | --- |
| 只有**答错的题**显示讲解按钮 | 5 题答错 3 题 → 3 个按钮 ✓ |
| 点击后弹窗打开 | `dialog: true` ✓ |
| 无 Key 时弹窗内部显示错误态而非崩溃 | `error: AI 讲解暂时不可用，请稍后再试` ✓ |
| 未重复弹 toast | 由 `request.js` 拦截器统一提示 ✓ |

因本机未配 `AI_API_KEY`，**无法验证真实讲解文本与缓存命中**（需配 Key 的环境）。

## 7. 实现要点

**加载态**：按题独立——`explainLoadingId` 记住正在请求的 `question_id`，只有那一个按钮转圈，
其余按钮仍可用。

**错误态**：弹窗内显示「AI 讲解暂时不可用，请稍后再试」，不关闭弹窗、不重复弹 toast
（拦截器已弹过一次）。

**缓存命中**：后端返回 `cached: true` 时，弹窗内显示「已命中缓存，未重复调用 AI」。

**弹窗关闭清理**：`destroy-on-close` + `@closed="resetExplain"` 双保险，清空讲解正文、
模型名、缓存标记与错误态，避免下次打开闪出上一次内容。

**超时**：单独设 25s（后端 `AI_TIMEOUT=20s` + 5s 网络余量），与 `ReviewPlay.vue`
的既有做法一致，避免「后端还在算、前端已超时」的假失败。

**路径**：`request.post('/explain', ...)` —— 不带 `/ai` 前缀，符合 issue #58 裁定的实际挂载路径。

## 覆盖的验收点

- [x] 结果页答错的题显示「AI 讲解这道题」按钮，答对的不显示
- [x] 点击后调 `POST /api/v1/explain`，传 `poem_id` / `question_type` / `your_answer`
- [x] 加载态按题独立，只有当前题按钮转圈
- [x] 错误态在弹窗内呈现，不崩溃、不重复提示
- [x] 缓存命中时有视觉提示
- [x] 弹窗关闭后清理状态
- [x] 超时 25s 覆盖后端 20s
- [x] `details[]` 提供 `poem_id`，不依赖前端反解 `question_id`
- [x] SPEC §4.2 #11 字段表与示例同步更新
- [x] 后端 50 个 / 全量 188 个用例通过；`npm run build` 通过
