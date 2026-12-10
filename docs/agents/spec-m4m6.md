# M4 复习 + M6 时间线 — To Spec & Ticket 归档

> 归档日期：2026-12-10
> 模块负责人：**Xuflowers（组长）**
> 后端 App：`review/` + `poets/`（`favorites/` 也由组长实现）
> 前端页面：`src/views/review/` + `src/views/poet-timeline/` + `src/views/poems/components/PoemCard.vue`（M2→M4 主动入口）

---

## 一、需求文档摘录

| F 编号 | 内容 | 对应 M4/M6 |
|---|---|---|
| F5/F6 复习计划 | 列出所有复习项，支持排序（mastery 升序/下次复习时间/错题数），**only_due=true 只看到期队列** | ✅ M4 |
| F6 复习答题 | 闪卡模式（显示→翻转→自判对错→更新 mastery） | ✅ M4 |
| F6 mastery 算法 | 答对 +15（上限 100）、答错 -10（下限 0）；排期按 mastery 区间 0-30→当天 / 31-60→3天 / 61-80→7天 / 81-100→14天 | ✅ M4 |
| F6 双入口 | **被动入口**（闯关答错自动入队）mastery=15；**主动入口**（诗词库加入复习）mastery=20 | ✅ M4 |
| F7 诗人时间线 | 左侧诗人列表（内部滚动，page_size=1000）+ 右侧生平时间线（PoetEvent 按 year 升序，内部滚动） | ✅ M6 |
| F9 加入复习 | 诗词库单首「加入复习」按钮（M2→M4 主动入口） | ✅ |

**Out of Scope（明确不做）**：Leaderboard、计时闯关、复习 session 管理（SPEC #13/#14/#16 字段规格债待补）、诗人地点（PoetEvent 无 place 字段）、地图可视化

---

## 二、SPEC 接口清单

### M4 复习

| # | 方法 | 路径 | 权限 | 关键字段 |
|---|---|---|---|---|
| **#13** | GET | `/api/v1/review` | 登录 | ?only_due=true&sort=mastery_asc/next_review/wrong_count |
| **#14** | POST | `/api/v1/review/record` | 登录 | body: `{poem_id, is_correct}` → 触发 mastery 算法 |
| **#15** | POST | `/api/v1/review/init/` | 登录 | body: `{poem_ids: [...]}` → 幂等 get_or_create，**主动入口 mastery=20** |
| **#16** | GET | `/api/v1/review/stats` | 登录 | `{total, due, mastery_avg, distribution:[0-30,31-60,61-80,81-100]}` |

### M6 时间线

| # | 方法 | 路径 | 权限 | 关键字段 |
|---|---|---|---|---|
| **#8** | GET | `/api/v1/poets` | 登录 | ?dynasty=&keyword=&page_size=1000 |
| **#19** | GET | `/api/v1/poets/{id}` | 登录 | 返回 Poet + events 按 year 升序 |
| 扩展 | GET | `/api/v1/poets/{id}/events` | 登录 | ?from_year=&to_year= 区间过滤 |

### 收藏（额外实现，SPEC 表格写"待开发"）

| # | 方法 | 路径 | 权限 |
|---|---|---|---|
| **#17** | POST | `/api/v1/favorites/{poemId}` | 登录 |
| **#18** | DELETE | `/api/v1/favorites/{poemId}` | 登录 |

## 三、数据模型

### ReviewItem（M4 核心）

```python
# backend/review/models.py
class ReviewItem(models.Model):
    user = ForeignKey(User, related_name='review_items')
    poem = ForeignKey(Poem, related_name='review_items')
    mastery = PositiveSmallIntegerField(default=20)   # 0-100
    wrong_count = PositiveIntegerField(default=0)
    right_count = PositiveIntegerField(default=0)
    next_review_at = DateTimeField(null=True)
    last_review_at = DateTimeField(null=True)
    unique_together = ['user', 'poem']  # 一人一首诗一条复习记录
```

### Poet + PoetEvent（M6）

```python
# backend/poets/models.py
class Poet(models.Model):
    name, dynasty, birth_year, death_year, bio
    Dynasties.choices = ['汉','三国','晋','南北朝','隋','唐','五代','宋','元','明','清','近代']

class PoetEvent(models.Model):
    poet = ForeignKey(Poet, related_name='events')
    year = IntegerField()
    title = CharField(max_length=200)
    description = TextField()
    # **无 place 字段**（SPEC G13 兜底：地点不录）
```

### Favorite（收藏）

```python
# backend/favorites/models.py
class Favorite(models.Model):
    user = ForeignKey(User)
    poem = ForeignKey(Poem)
    created_at = DateTimeField(auto_now_add=True)
    unique_together = ['user', 'poem']
```

---

## 四、跨模块联动（M4 新增 services.py）

```
M3→M4 被动入口（闯关答错自动入复习）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
backend/challenge/views.py L130-134:
  try:
      from review.services import enqueue_wrong_poems
      enqueue_wrong_poems(user_id, graded['details'])
  except Exception:
      pass  # ← 吞异常，review 崩不影响闯关返回

backend/review/services.py:
  extract_wrong_poem_ids(details) → 从 question_id "poemId:type" 提取答错的 poem_ids
  enqueue_wrong_poems(user_id, details) → transaction.atomic() 批量 get_or_create
      已存在: wrong_count += 1, **不改 mastery**
      不存在: mastery=15（比主动入口低 5）, wrong_count=1

M2→M4 主动入口（诗词库手动加入复习）
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
frontend: PoemCard.vue emit('addToReview') → PoemList.vue 调 /review/init/
backend:  #15 init 接口 get_or_create，default mastery=20
```

---

## 五、关联 Ticket / Issue

| Issue | 标题 | 状态 |
|---|---|---|
| **#7** | M4 复习 + M6 时间线 SPEC 任务 | ✅ closed |
| **#31** | 渲染规约 §9.4 .page 样式重复（willow-yo 提，等他开 PR） | ⏸ open |
| **#42** | M3→M4 联动提案（已裁定，联动已实现 commit `22063e9`） | ✅ closed |
| **#43** | docs/spec PR 正式化联动 + 双入口 | ✅ merged |
| **SPEC 文档债** | #13/#14/#16 字段级定义缺失 | ⏸ 下次 M4 session 管理时补 |

## 六、Git Commit 证据（59 个，精选与 M4/M6 直接相关的）

| Hash | 日期 | 分支 | 内容 |
|---|---|---|---|
| `3c30c07` | 12-03 | skeleton | feat: M4 复习模式 + M6 诗人生平时间线 |
| `1c84f06` | 12-05 | feature/m4-review-play | feat(M4): 实现完整复习答题流程 |
| `bf41446` | 12-05 | fix/m6 | fix(M6): 诗人档案列表空 + 默认 page_size 10→1000 |
| `54fa564` | 12-05 | fix/m6 | fix(M6): 禁页面滚动 + 侧栏翻页 + 详情内部滚动 |
| `4ae57f7` | 12-06 | fix/m6 | fix(M6): 诗人侧栏从分页改内部滚动 |
| `720a53c` | 12-05 | fix/util | fix: _ok() 统一响应体返回 tuple 导致 DRF 500 |
| `3303f2f` | 12-05 | feat: 收藏 + tests | feat: 实现 #17 #18 收藏接口 + 54 tests |
| `7d1c9f8` | 12-05 | fix(review) | fix(review): 接入 JWT 认证 — request.user.pk |
| `22063e9` | 12-06 | feat/linkage | feat(linkage): **闯关答错的诗词自动入复习队列** |
| `f3e494f` | 12-06 | refactor | refactor(review): 移除演示代码（initDemo + mockAnswer） |
| `3fd1f0d` | 12-06 | feat(review) | feat(review): M2→M4 主动入口 — 诗词库单首加入复习 |
| `70f1bea` | 12-06 | docs(spec) | docs: 正式化 M3→M4 联动 + M2→M4 入口（PR #43） |

## 七、测试覆盖

| App | Tests | 覆盖范围 |
|---|---|---|
| **review** | **25** | #13/#14/#15/#16 全接口 + mastery 算法 4 段边界 + 联动 5 条 E2E |
| **poets** | **18** | #8/#19 + events 区间过滤 + PoetEvent 按 year 升序 |
| **favorites** | **11** | #17/#18 + 幂等 + 未登录禁止 |
| **challenge 联动相关** | **6** | 被动入口 passive mastery=15 + 已存在 wrong_count+=1 + try/except 吞异常 |

---

## 八、实现要点（"为什么这样做"）

1. **双入口初始 mastery 不同** — 闯关答错（passive=15）vs 主动加入（active=20）。理由：闯关刚答错过应该从更低的起点开始复习
2. **已存在 ReviewItem 只 wrong_count+=1 不改 mastery** — 理由：用户如果主动复习过某首诗（mastery 可能已升到 60），然后闯关又答错了，此时把 mastery 拉回 15 反而破坏用户自己的节奏
3. **services 纯函数 + 调用方 try/except** — 不碰 HTTP，challenge/views.py 里用 try/except 隔离，review 模块崩了不影响闯关判分返回
4. **page_size=1000 替代诗人列表分页** — 前端侧栏内部滚动，数据量小（15 个诗人）不需要分页，分页反而导致"列表看不到所有诗人"
5. **PoetEvent 无 place 字段** — SPEC G13 兜底：地点信息不录，保持 PoetEvent 轻量
6. **favorites 路由设计** — `@api_view(['POST','DELETE'])` 挂同一路由 `favorites/<poem_id>/`，靠 HTTP 方法分发
7. **_ok() 统一响应体** — 所有接口返回 `{code: 0, message: "ok", data: {...}}`，后来修了 "return _ok(...) → _ok(..., status_code=xxx)" 不返回 tuple 的 bug
8. **transaction.atomic + update_fields** — `RecordResult` 里 `ReviewItem.objects.filter(id=item.id).update_fields(...fields)` 只改必要字段，减少写锁竞争
