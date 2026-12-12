# 小组开发约定（DEVELOPMENT GUIDE）

> **这是本仓库的 AI 入口文件。** 任何组员在自己的分支上启动 AI 编程时，AI 必须首先读取本文件 + `GLOSSARY.md` + `docs/技术规范.md` 中自己负责的模块章节。

## 一、我的身份与职责（每位组员的 AI 拉取指令）

每位组员在开始自己的功能分支前，必须把下方对应段落**原样复制给你的 AI**（或粘贴到 Claude Code / Copilot 的系统提示）。**AI 必须先读取这些文件再动代码。**

### 🎯 Xuflowers（组长） —— M4 复习模式 + M6 诗人生平时间线

```
你在一个 Vue 3 + Django + MySQL 的古诗词 Web 平台项目中，我是组长，负责 M4 复习模式 和 M6 诗人生平时间线 两个模块。
动代码前按顺序读取：
1. ./DEVELOPMENT.md（本文件）
2. ./GLOSSARY.md
3. ./docs/技术规范.md §3.3（掌握度算法）、§3.5（时间线）、§4.2 接口 #13–18
4. ./docs/需求文档.md F6、F8
5. ./docs/分工表.md（确认职责边界）
6. ./docs/adr/ADR-0001-tech-stack.md（技术栈约束）

需要补全的 SPEC 章节：
- G13（poet_events 无 place 时的接口兜底约定）：在 feature/poet-timeline 分支开发中补全
- 接口 #13–18 的字段级定义：在各自接口 PR 中同步更新 SPEC 表

分支：feature/review、feature/poet-timeline
禁止越界改动：M1/M5（shangfendaji）、M2（yefan123123）、M3（willow-yo）的目录不要动。
```

### 🎯 shangfendaji（副组长） —— M1 登录/注册 + M5 管理员/用户

```
你在一个 Vue 3 + Django + MySQL 的古诗词 Web 平台项目中，我负责 M1 登录/注册 和 M5 管理员/用户 两个模块。
动代码前按顺序读取：
1. ./DEVELOPMENT.md（本文件）
2. ./GLOSSARY.md
3. ./docs/技术规范.md §4.2 接口 #1–3 / #19–20、§4.3 错误码
4. ./docs/需求文档.md F1、F2、F7
5. ./docs/分工表.md（确认职责边界）
6. ./docs/adr/ADR-0001-tech-stack.md（技术栈约束）

需要补全的 SPEC 章节：
- G10（JWT 过期时间、刷新 token、答题中途续期）：在 feature/auth-login 分支开发中补全
- G11（JWT 黑名单 / 密码修改后旧 token 失效）：同上
- 接口 #1–3 / #19–20 的字段级定义：在各自接口 PR 中同步更新 SPEC 表

分支：feature/auth-login、feature/admin
禁止越界改动：M2（yefan123123）、M3（willow-yo）、M4/M6（Xuflowers）的目录不要动。
```

### 🎯 willow-yo —— M3 闯关模式

```
你在一个 Vue 3 + Django + MySQL 的古诗词 Web 平台项目中，我负责 M3 闯关模式。
动代码前按顺序读取：
1. ./DEVELOPMENT.md（本文件）
2. ./GLOSSARY.md
3. ./docs/技术规范.md §3.2（5 种题型）、§3.3（闯关规则）、§4.2 接口 #9–12
4. ./docs/需求文档.md F5
5. ./docs/分工表.md（确认职责边界）
6. ./docs/adr/ADR-0001-tech-stack.md（技术栈约束）

需要补全的 SPEC 章节：
- 接口 #9–12 的字段级定义：在 feature/challenge 分支 PR 中同步更新 SPEC 表

分支：feature/challenge
禁止越界改动：M1/M5（shangfendaji）、M2（yefan123123）、M4/M6（Xuflowers）的目录不要动。
```

### 🎯 yefan123123 —— M2 诗词库管理

```
你在一个 Vue 3 + Django + MySQL 的古诗词 Web 平台项目中，我负责 M2 诗词库管理。
动代码前按顺序读取：
1. ./DEVELOPMENT.md（本文件）
2. ./GLOSSARY.md
3. ./docs/技术规范.md §2（目录结构）、§3.1 表结构（poems / poets）、§4.2 接口 #4–8
4. ./docs/需求文档.md F3、F4
5. ./docs/分工表.md（确认职责边界）
6. ./docs/adr/ADR-0001-tech-stack.md（技术栈约束）

需要补全的 SPEC 章节：
- G12（诗词批量导入 JSON/CSV 上传接口）：在 feature/poem-crud 分支开发中补全
- 接口 #4–8 的字段级定义：在各自接口 PR 中同步更新 SPEC 表

分支：feature/poem-crud
禁止越界改动：M1/M5（shangfendaji）、M3（willow-yo）、M4/M6（Xuflowers）的目录不要动。
```

---

## 二、标准开发流程（AI 必须遵守）

```
1. git checkout develop && git pull
2. git checkout -b feature/<你的模块>     ← 分支名与分工表一致
3. 启动 AI 编程，粘贴"第一节 · 我的身份"的对应段落
4. AI 读取 DEVELOPMENT + GLOSSARY + SPEC + 需求 + 分工表 + ADR
5. AI 按模块边界编写代码，禁止跨目录改动其他成员的模块
6. 每完成一个功能点：小步 commit，信息格式 type(scope): 中文描述
7. push 分支到 origin
8. 在 GitHub 发起 → develop 的 PR
9. PR 模板填全：关联 issue、自测证据、提交前检查清单
10. 至少 1 名其他组员 review 后合并；合并后删除分支
11. 合入 develop 后，在自己的 SPEC 补全 PR 中把对应"开发补全"章节更新为"已实现"
```

## 三、SPEC 开发补全规则

- G9–G14 的每个条目由对应负责人在自己的 PR 中补全，**禁止组长代补全**。
- 补全的内容包含：接口字段名、类型、是否必填、示例请求、示例响应。
- 补全后把该章节的"开发补全"注释删掉，状态改为"已实现"。
- 同一次 PR 中必须包含：后端 serializer 代码 + 前端 axios 封装 + SPEC 表格更新。

## 四、提交信息规范（AI 强制使用）

格式：`type(scope): 中文描述`

| type | 适用场景 |
| --- | --- |
| feat | 新功能接口或页面 |
| fix | 缺陷修复 |
| docs | 文档变更（SPEC 补全、分工表更新等） |
| refactor | 重构，不改变对外行为 |
| test | 新增或修改测试 |
| chore | 配置、依赖、目录结构 |
| merge | 合并提交（见下方「merge commit 约定」） |

**merge commit 约定**（本节 type 表的补充条款）：

- 合入他人分支时若产生 merge commit，type 用 `merge`，**不要**借用 `feat`/`chore`。
- scope 填**被合入的分支或 PR 的标识**，例如 `merge(#53)` 表示合入 PR #53。
  这里的 `#N` 是 PR 号而非 issue 号 —— scope 表示「合入了谁」，不是「这解决了哪个问题」。
- 完整的 issue 号与一句话说明写在描述里：`merge(#53): 合入 AI 接口封装（issue #53）`。
- merge commit 不做代码审查对象：代码审查针对被合入分支自己的 feature commit。
- **禁止**用 rebase / force push 改写已存在的 merge 历史，需要更正时新开 commit。

示例：
- `feat(auth): 实现注册接口，参数校验用户名唯一性`
- `feat(challenge): 实现动态关卡随机抽题，每关 5 题且题型去重`
- `docs(spec): 补全接口 #4-8 字段级定义，完成 G9`
- `docs(spec): 补全 G10 JWT 过期时间 24h + 自动刷新 7d`
- `merge(#53): 合入 AI 接口封装（issue #53）`

## 五、安全红线（AI 必须遵守）

1. `.env` **绝对禁止入库** —— Django settings.py 所有密钥从环境变量读取。
2. 密码只存 **BCryptSHA256 加盐哈希**（`BCryptSHA256PasswordHasher`，settings.py 首位 hasher）—— **严禁明文、严禁 MD5、严禁 PBKDF2 作为首位 hasher**。依赖 `poetry add bcrypt`。
3. SQL 一律用 Django ORM —— **严禁字符串拼接 SQL**。
4. 后端每个接口都做角色校验 —— **不能只靠前端隐藏菜单**。
5. 演示数据必须脱敏 —— 诗词种子数据用真实诗词但不含真实用户姓名/学号。
6. 提交前自查暂存区：AI 生成的 `.env` 或密钥文件必须立即 `git rm --cached` 后重提。

## 六、测试证据（强制要求）

- 每次 PR 必须附带**原始测试证据**（接口测试脚本输出、浏览器截图、单元测试报告），**禁止口头说"已测试通过"**。
- 证据存放于 `docs/test-reports/<模块名>-<日期>.md` 或 `.png`。
- 失败用例不要删除，修复后保留前后对比。

## 七、答辩准备（组长）

答辩前组长导出以下材料到 `docs/defense/`：

```bash
git shortlog -sn origin/main                    # 每位成员提交数
git log --oneline origin/main..origin/develop  # develop 合入的 PR 列表
```

同时组长准备：
- 哪些代码是 AI 生成的、哪些是本人改写的（逐模块列出）
- 至少 1 个"把 AI 拉回来"的实例（含原始 AI 输出、问题判定、修正方案）

## 八、后端依赖与虚拟环境（Poetry）

`backend/` 的依赖与虚拟环境统一由 **Poetry** 管理，**不再使用** `requirements.txt`，也不要直接 `pip install`。

- 虚拟环境固定在 `backend/.venv/`（`poetry.toml` 已配置 `virtualenvs.in-project`，该目录已 gitignore，不入库）。
- 首次拉代码后：

```bash
cd backend
poetry install            # 创建 .venv 并安装全部依赖
poetry run python manage.py migrate
poetry run python manage.py runserver
```

- 新增运行时依赖：`poetry add <包名>`；开发依赖：`poetry add --group dev <包名>`。
- 依赖变更后必须一起提交 `pyproject.toml` 与 `poetry.lock`，保证组员环境一致。
- Python 版本限定为 `>=3.10,<4.0`（见 `backend/pyproject.toml`），建议统一用 3.12。

## 九、演示管理员账号

课程演示统一使用以下 Django Admin 账号，**仅限演示环境，禁止用于生产或真实数据**：

| 项目 | 值 |
| --- | --- |
| 管理后台地址 | `/admin/` |
| 账号 | `admin` |
| 密码 | `123456` |

- 账号由 `users` 应用的数据迁移 `0001_seed_admin` 在 `poetry run python manage.py migrate` 时自动创建；已存在时不会覆盖，组员改过密码也不会被重置。
- `0001_seed_admin` 用 `make_password`，如果 migration 运行时 settings.py 首位 hasher 已是 BCryptSHA256 → 直接 BCrypt；如果首次 migrate 时 settings 还没 BCrypt（shangfendaji 改 UserProfile 前）→ 种子账号是 PBKDF2，**登录成功后再改一次密码就自动升级成 BCrypt**（Django 内置重哈希逻辑）。
- 如需额外管理员：`poetry run python manage.py createsuperuser`（命令为 `createsuperuser`，不要写成 `createsuper`）。
- 密码统一用 `BCryptSHA256PasswordHasher` 加盐哈希存储（settings.py 已配置首位），符合「密码不明文入库」红线；但 `123456` 属弱口令，**只允许出现在演示库**。
