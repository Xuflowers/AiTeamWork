# M2 诗词库 — To Spec & Ticket 归档

> 归档日期：2026-12-10
> 模块负责人：**yefan123123**
> 后端 App：`poems/`
> 前端页面：`src/views/poems/` + `src/views/poems/components/`

---

## 一、需求文档摘录

| F 编号 | 内容 | 对应 M2 |
|---|---|---|
| F4 诗词浏览 | 按朝代/诗人/标签/关键词筛选 | ✅ |
| F4 诗词详情 | 查看原文 + 白话翻译 + 赏析 | ✅ |
| F4 诗词管理（管理员） | 增删改单首 + CSV/JSON 批量导入 | ✅ |
| F9 加入复习 | 诗词库单首"加入复习"按钮（M2→M4 主动入口） | ✅ 前端由组长实现，后端零改动 |

**Out of Scope**：全文搜索（仅关键词匹配标题/作者/正文）、诗词推荐算法、用户评分/评论

---

## 二、SPEC 接口清单

| # | 方法 | 路径 | 权限 | 关键字段 |
|---|---|---|---|---|
| **#4** | GET | `/api/v1/poems` | 登录 | ?dynasty=&poet=&tag=&keyword=&page=&size= |
| **#5** | POST | `/api/v1/poems` | 管理员 | title, content, dynasty, poet_name, tags |
| **#6** | PUT/PATCH | `/api/v1/poems/{id}` | 管理员 | 同新增字段 |
| **#7** | DELETE | `/api/v1/poems/{id}` | 管理员 | 删除前统计 `review_items`，返回 `deleted_review_items` |
| **#22** | GET | `/api/v1/poems/{id}` | 登录 | 返回完整 Poem |
| **#23** | POST | `/api/v1/poems/import` | 管理员 | CSV/JSON 双格式，幂等（按 title+content 去重） |

## 三、数据模型

```python
# backend/poems/models.py
class Poem(models.Model):
    title = CharField(max_length=100)
    content = TextField()
    dynasty = CharField(max_length=10, choices=Poet.Dynasties.choices)  # ← ChoiceField 封死跨表约束
    poet = ForeignKey(Poet, null=True, blank=True, on_delete=SET_NULL)  # poet_name 导入时自动建档
    poet_name = CharField(max_length=50)  # 存储时回填 poet.name
    translation = TextField(blank=True)
    appreciation = TextField(blank=True)
    tags = CharField(max_length=200, blank=True)  # 逗号/竖线分隔
    created_at / updated_at = DateTimeField(auto_now_add/auto_now)
```

- ** dynasty 校验**：serializers.py 用 `ChoiceField(Poet.Dynasties.choices)` 防止绕过朝代选择
- **CSV 表头**：`title,content,dynasty,poet_name,translation,appreciation,tags`

---

## 四、关联 Ticket / Issue

| Issue | 标题 | 状态 |
|---|---|---|
| **#3** | M2 诗词库后端任务拆分 | ✅ closed |
| **#5** | M2 诗词库 SPEC 任务 | ✅ closed |
| **#41** | feature/poem-crud PR（含两个未合入的新 commit：导入漏洞修复 + 分页修复） | ✅ merged |

## 五、Git Commit 证据（15 个）

| Hash | 日期 | 分支 | 内容 |
|---|---|---|---|
| `0c7eda7` | 12-03 | feature/poem-crud | feat(poems): Poem 模型补 dynasty 与时间戳 |
| `f683173` | 12-03 | feature/poem-crud | feat(poems): 实现接口 #4-#7 + #23 批量导入 |
| `aed601a` | 12-03 | feature/poem-crud | test(poems): 22 条接口测试覆盖 |
| `a64e201` | 12-03 | feature/poem-crud | feat(poems): 前端 axios 封装与诗词库页面 |
| `c8c36d1` | 12-03 | feature/poem-crud | docs(spec): 补全 M2 接口字段定义 |
| `a0ef98f` | 12-03 | feature/poem-crud | fix(ui): 主题色压深，文字对比度 WCAG AA |
| `22333f5` | 12-03 | feature/poem-crud | fix(ui): Element Plus 中文语言包 |
| `5b5ecab` | 12-03 | feature/poem-crud | fix(poems): 标签对比度 |
| `5013a93` | 12-03 | feature/poem-crud | docs(test): 无障碍验证记录 |
| `e3ef5ee` | 12-05 | feature/poem-crud | feat(poems): 拆分组件 + 错误处理 + 响应式 |
| `634edf9` | 12-05 | feature/poem-crud | fix(poems): 修正诗人下拉分页参数（**PR #41 里的修复**） |
| `1e62b1f` | 12-06 | feature/poem-crud | fix(poems): 堵住导入绕过朝代校验的漏洞（**PR #41 里的修复**） |

## 六、测试覆盖（poems 36 tests 全绿）

| 覆盖 | 数量 |
|---|---|
| #4 列表 + 各筛选参数 | ✅ |
| #5 新增 + dynasty ChoiceField 校验 | ✅ |
| #6 修改 | ✅ |
| #7 删除 + deleted_review_items | ✅ |
| #23 CSV 导入 + 幂等 + poet 自动建档 | ✅ |
| #22 详情 | ✅ |

---

## 七、实现要点（"为什么这样做"）

1. **dynasty 用 ChoiceField 而不是 CharField** — 防止 `views.py` 的 `_normalize_dynasty()` 归一化后仍有非法值入库（如用户输入"唐朝"归一化到"唐"才能过）
2. **poet_name 自动建档** — 导入 CSV 时如果 Poet 表里没有对应诗人，`get_or_create` 自动建一条（name+dynasty 匹配）
3. **批量导入幂等** — 按 title+content 匹配已有记录就地修正（不破坏 review/challenge 的外键引用）
4. **PR #41 的两个修复** — 1e62b1f（ChoiceField 封死朝代校验）+ 634edf9（诗人下拉 page_size 从 10 改 1000，result 字段从 data.list 改 data）
