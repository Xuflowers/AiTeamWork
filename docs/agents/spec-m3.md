# M3 闯关 — To Spec & Ticket 归档

> 归档日期：2026-12-10
> 模块负责人：**willow-yo**
> 后端 App：`challenge/`
> 前端页面：`src/views/challenge/`

---

## 一、需求文档摘录

| F 编号 | 内容 | 对应 M3 |
|---|---|---|
| F5 闯关关卡 | 按难度动态生成关卡（关卡数=⌊诗词总数/5⌋），**不落库** | ✅ |
| F5 五种题型 | 选择题 / 判断题 / 填空题 / 上下句匹配 / 作者匹配 | ✅ |
| F5 判分 | 每题答对 +20 分，单关 5 题满分 100，≥60 通过 | ✅ |
| F5 闯关记录 | 历史成绩 + 最好成绩 + 通过时间 | ✅ |
| F5→F6 联动 | **闯关答错 → 自动入复习队列**（#11 submit 尾部 try/except 调用） | ✅ **组长实现的后端 hook** |

**Out of Scope**：排行榜（leaderboard）、计时挑战、难度分级闯关、社交分享

---

## 二、SPEC 接口清单

| # | 方法 | 路径 | 权限 | 关键字段 |
|---|---|---|---|---|
| **#9** | GET | `/api/v1/levels` | 登录 | 返回关卡索引数组 `[{index, total_poems}]`，不落库 |
| **#10** | GET | `/api/v1/challenge/{levelIndex}` | 登录 | 返回 5 道题（`question_id` 格式 `poemId:questionType`） |
| **#11** | POST | `/api/v1/challenge/{levelIndex}/submit` | 登录 | body: `[{question_id, user_answer}]` → 返回 `{score, passed, details: [{correct, poem_id}]}` |
| **#12** | GET | `/api/v1/challenge/records` | 登录 | 返回当前用户所有闯关记录 + 每关最好成绩 |

## 三、数据模型（特殊）

```python
# backend/challenge/models.py — 模型极简！
class ChallengeRecord(models.Model):
    """只存闯关结果，**不落库每道题的详情**（动态生成，不需要持久化）"""
    user = ForeignKey(User, ...)
    level_index = PositiveIntegerField()
    score = PositiveSmallIntegerField()
    max_score = PositiveSmallIntegerField(default=100)
    passed = BooleanField(default=False)
    best_score = PositiveSmallIntegerField(null=True)  # 最好成绩（同一关多次闯关后取 max）
    first_passed_at = DateTimeField(null=True)         # 首次通过时间
    attempt_count = PositiveIntegerField(default=1)
    unique_together = ['user', 'level_index']          # 每关只一条记录，并发靠 IntegrityError 兜底
```

**不存**：每道题的 user_answer、question_id、动态题目内容（全部在 services.py 运行时生成）

---

## 四、关联 Ticket / Issue

| Issue | 标题 | 状态 |
|---|---|---|
| **#32** | feature/challenge PR（M3-1 关卡列表） | ✅ merged |
| **#33** | 决策：M3-1 分支是否 rebase（组长裁定：无需） | ✅ closed |
| **#35** | feature/challenge-questions PR（M3-2 五种题型） | ✅ merged |
| **#36** | feature/challenge-grading PR（M3-3 判分与结果页） | ✅ merged |
| **#37** | feature/challenge-records PR（M3-4 闯关记录） | ✅ merged |
| **#39** | fix/challenge-degraded-levels PR（题库不足三轮降级） | ✅ merged |
| **#40** | 同上 squash merge 到 develop | ✅ merged |

## 五、Git Commit 证据（10 个）

| Hash | 日期 | 分支 | 内容 |
|---|---|---|---|
| `280150f` | 12-04 | feature/challenge | feat(challenge): 动态关卡列表 + 闯关页骨架（M3-1） |
| `7eb9d5b` | 12-04 | feature/challenge | fix: 第一轮代码审查修复（路径、通关推导、渲染规范） |
| `76d2a4a` | 12-04 | feature/challenge | fix: 第二轮审查修复 |
| `92efec0` | 12-04 | feature/challenge-questions | feat(challenge): 五种题型出题 + 答题页（M3-2） |
| `c9307a1` | 12-04 | feature/challenge-grading | feat(challenge): 提交判分 + 结果页（M3-3） |
| `89bb6ba` | 12-04 | feature/challenge-grading | fix: 按代码审查修正判分接口 |
| `f364126` | 12-05 | feature/challenge-records | feat(challenge): 闯关成绩接口（M3-4） |
| `22d11db` | 12-05 | feature/challenge-records | fix: 补齐成绩明细页 |
| `7d1b775` | 12-05 | fix/challenge-degraded-levels | fix(challenge): **题库不足时三轮降级分配**（Issue #39） |

## 六、测试覆盖（challenge 48 tests 全绿）

| 覆盖 | 数量 |
|---|---|
| #9 关卡列表 + 诗词不足时降级 | ✅ |
| #10 五种题型生成 | ✅ |
| #10 题库不足三轮降级 | ✅ PR #40 新增 6 个测试 |
| #11 submit 判分 + score≥60 passed | ✅ |
| #11 提交后触发 M3→M4 联动（passive mastery=15） | ✅ 组长实现 |
| #12 闯关记录 + best_score 计算 | ✅ |
| 边界：并发重复提交（IntegrityError 兜底） | ✅ |
| 边界：user_answer 为空 / question_id 格式污染 | ✅ |

---

## 七、实现要点（"为什么这样做"）

1. **ChallengeRecord 不落库题目详情** — 关卡是动态生成的，同一关每次进题不一样，落库没有意义
2. **IntegrityError 兜底并发** — 同时提交同一关两次，靠 `unique_together` + IntegrityError 回读已有记录，不报错
3. **三轮降级（PR #40 核心）** — 当诗词库素材不够 5 种题型各 1 首时：
   - 第一轮：每种题型各抽 1 首（理想情况）
   - 第二轮：缺哪种就从其余诗词里补
   - 第三轮：如果仍不够，重复利用已选诗词的不同题目角度
4. **#11 submit 尾部 try/except 调用 review** — 组长在 commit `22063e9` 加的，`services.enqueue_wrong_poems(user_id, graded['details'])`，异常吞掉不阻断闯关返回
5. **question_id 格式 `poemId:questionType`** — 前端发回来后，后端从 `:` 前取 poem_id，后取题型，解耦 poem 和 question
