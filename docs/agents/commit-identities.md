# 提交身份记录（Git Author 档案）

> 状态：**记录用，不做合并**
> 起草：shangfendaji（副组长）｜日期：2026-12-11
> 用途：留存仓库内出现的全部 Git 提交身份，供答辩材料（`git shortlog -sn`）核对口径
> 处理决定：**不使用 `.mailmap` 合并**，各身份原样保留，仅在此登记事实

---

## 一、为什么单独建档

`docs/分工表.md:3` 写有：

> 认领了但查不到提交的成员，个人作品分按 0.8 系数核减。

`DEVELOPMENT.md:153` 要求答辩前由组长导出：

```bash
git shortlog -sn origin/main
```

但仓库里同一个人的提交分散在多个姓名/邮箱下，`git shortlog -sn` 会把一个人的工作量拆成多行。本文件把事实记录下来，供组长在核算时对照。

---

## 二、全仓身份汇总（`git log --all --format="%an|%ae"` 精确统计）

| 提交数 | 姓名 | 邮箱 | 判定 |
| --- | --- | --- | --- |
| 60 | `Xuflowers` | `3294165457@qq.com` | 组长，身份唯一 |
| 15 | `yefan123123` | `289112664+yefan123123@users.noreply.github.com` | 身份唯一 |
| 10 | `willow-yo` | `249771284+willow-yo@users.noreply.github.com` | 身份唯一 |
| 9 | `shangfengdaji` | `3462191790@qq.com` | **同人·拼写变体**（少一个 n） |
| 5 | `元素` | `lmx918918@163.com` | **同人·另一台机器** |
| 3 | `shangfendaji` | `shangfendaji@users.noreply.github.com` | 同人·GitHub noreply |
| 2 | `shangfendaji` | `3462191790@qq.com` | 同人·主邮箱 |

**合并口径**：`shangfendaji` 实际共 **19 个提交**（9 + 5 + 3 + 2）。

按原始 `git shortlog -sn` 输出，这 19 个会被拆成 4 行：60 / 15 / 10 / 9 / 5 / 3 / 2，肉眼不易看出属于同一人。

---

## 三、同人判定依据（可复核）

### 3.1 `shangfengdaji`（3462191790@qq.com）= `shangfendaji`

**证据一**：邮箱完全相同（`3462191790@qq.com`），只是姓名拼写少一个 `n`。

**证据二**：该邮箱下的提交，内容全部属于 M1/M5 模块，与本人在 `docs/分工表.md:10` 登记的负责范围一致：

| commit | 日期 | 内容 |
| --- | --- | --- |
| `5c770ba` | 2026-11-27 | `docs(agents): 配置 issue tracker 与领域文档约定 (#1)` |
| `f543f55` | 2026-12-03 | `feat(users): 新增用户资料模型与后台维护入口` |
| `92562e7` | 2026-12-03 | `feat(users): 新增用户资料模型与后台维护入口` |
| `90370c4` | 2026-12-03 | `feat(auth): 实现注册接口与统一响应体错误码` |
| `80f0651` | 2026-12-03 | `fix(auth): 补注册接口所需的异常处理器与 6 位密码校验配置` |
| `a02deb2` | 2026-12-03 | `feat(auth): 实现登录/登出接口与 JWT 认证` |
| `cc1d12a` | 2026-12-03 | `feat(auth): 前端登录/注册闭环与用户态持久化` |
| `2cd5ae2` | 2026-12-03 | `feat(admin): 实现管理员用户列表与启停接口` |
| `9f006b7` | 2026-12-04 | `fix(frontend): 修复登出用户名残留与登录页侧边栏` |
| `aa28c6d` | 2026-12-04 | `fix(frontend): 未登录公开页面增加导航骨架` |
| `0a5f7b5` | 2026-12-03 | `chore(deps): 迁移 Poetry 并增加演示管理员种子 (#9)` |

**证据三**：GitHub 侧合并记录可对上。`0a5f7b5` 关联 PR #9、`5c770ba` 关联 PR #1，两个 PR 的 author 均为 `shangfendaji`。

### 3.2 `元素`（lmx918918@163.com）= `shangfendaji`

**证据一**：提交内容与本人 PR 一一对应。

| commit | 日期 | 内容 | 对应 PR（author = shangfendaji） |
| --- | --- | --- | --- |
| `290e915` | 2026-12-04 | `feat(admin): 前端用户管理页 — 表格/分页/禁用启用/状态标签` | **PR #30** `feat(admin): M5 前端用户管理页 + M1/M5 SPEC 收口（T6+T7）` |
| `7bbc404` | 2026-12-06 | `merge: develop 进 feature/poem-crud` | **PR #41** `feat(poems): M2 组件化拆分...` |
| `3cc6925` | 2026-12-06 | `docs(requirements,spec): 提案 M3->M4 联动 + M2->M4 主动入口，待组长评审` | **PR #43** `docs(requirements,spec): 正式化 M3→M4 联动 + M2→M4 入口文档` |
| `40fa568` | 2026-12-06 | `Merge remote-tracking branch 'origin/develop' into docs/m3-m4-linkage` | 同上（PR #43） |
| `eaca4b5` | 2026-12-06 | `docs(requirements,spec): 正式化 M3->M4 联动 + M2->M4 入口文档，升版 v1.1/v1.2` | 同上（PR #43） |

**证据二**：`290e915` 是 M5 管理员前端页，属 `frontend/src/views/admin/`，该目录在 `docs/分工表.md:10` 登记为本人的负责范围。PR #30 由 `shangfendaji` 提交并合并。

**证据三**：`eaca4b5` 已确认进入 `origin/develop` 与 `origin/main`（`git branch -r --contains eaca4b5` 验证），即这批提交是已合入的正式产出，非旁支实验。

**原因推测**：`元素` + `lmx918918@163.com` 应是另一台机器上的本地 `git config user.name/user.email` 配置，提交时未与主邮箱对齐。

### 3.3 `shangfendaji@users.noreply.github.com`

GitHub 网页端操作（如在线编辑、网页合并）生成的 noreply 邮箱，天然属于本人。

| commit | 日期 | 内容 |
| --- | --- | --- |
| 3 个 | — | 本文件所属分支（`docs/v1.5-scope`）上的 v1.5 文档提交 |

---

## 四、合并后的真实工作量

| 成员 | 原始行数（`shortlog`） | 实际提交数 |
| --- | --- | --- |
| Xuflowers | 60 | **60** |
| yefan123123 | 15 | **15** |
| **shangfendaji** | 9 / 5 / 3 / 2（4 行） | **19** |
| willow-yo | 10 | **10** |
| **合计** | 6 行 | **104** |

---

## 五、对答辩材料的建议（供组长决定）

**不做代码层面的合并**（不加 `.mailmap`，不改写历史），理由：

1. 改写 commit 历史需要 `filter-branch` / `filter-repo` + 强推，风险远大于收益；
2. 期末作业已近收尾，动历史会让所有组员的本地仓库失同步；
3. `.mailmap` 虽只影响显示，但会让 `git shortlog` 与 GitHub 网页显示的贡献者列表不一致，反而多一处要解释的地方。

**建议做法**：答辩材料中**手工列一张对照表**（即本文件 §二/§四），并在汇报时口头说明一句「本人早期在两台机器上用了不同的 git 用户名，实际提交 19 个」。成本一句话，效果等同。

若组长仍希望自动化，`.mailmap` 的最简写法（**仅显示层生效，不改历史**）：

```text
shangfendaji <3462191790@qq.com>      <lmx918918@163.com>
shangfendaji <3462191790@qq.com>      <shangfendaji@users.noreply.github.com>
shangfendaji <3462191790@qq.com>      shangfengdaji <3462191790@qq.com>
```

但**本次不实施**，仅作备选记录在此。

---

## 六、其余成员核对结论

| 成员 | 结论 |
| --- | --- |
| Xuflowers | 身份唯一，60 提交，无异常 |
| yefan123123 | 身份唯一，15 提交，无异常 |
| willow-yo | 身份唯一，10 提交，无异常 |

**除 `shangfendaji` 外，其余三人无身份分散问题。**

---

## 变更记录

| 日期 | 版本 | 变更内容 | 变更人 |
| --- | --- | --- | --- |
| 2026-12-11 | 1.0 | 首版：登记 7 个 Git 身份、判定 5 个为同一人、给出合并后工作量与答辩建议；明确不做 `.mailmap` 合并 | 副组长（shangfendaji） |
