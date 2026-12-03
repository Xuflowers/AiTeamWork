# 小组开发约定（DEVELOPMENT GUIDE）

> **这是本仓库的 AI 入口文件。** 任何组员在自己的分支上启动 AI 编程时，AI 必须首先读取本文件 + `GLOSSARY.md` + `docs/技术规范.md` 中自己负责的模块章节。

---

## 零、快速启动（每位组员必须完成一次）

```bash
# === 后端 ===
cd backend
pip install -r requirements.txt
copy .env.example .env              # Windows PowerShell
# 编辑 .env：填 DATABASE_URL = mysql://user:pass@127.0.0.1:3306/poetry_platform
# 建库：CREATE DATABASE poetry_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
python manage.py migrate            # 首次运行，生成所有表
python manage.py seed_admin         # 🔥 必须跑！创建演示管理员
python manage.py runserver          # → http://127.0.0.1:8000/api/v1/

# === 前端 ===
cd frontend
npm install
copy .env.example .env              # Windows PowerShell（前端 .env 可选）
npm run dev                         # → http://localhost:5173  （自动代理 /api → 8000）
```

### 🔑 演示账号

| 角色 | 用户名 | 密码 | 用途 |
| --- | --- | --- | --- |
| **管理员** | `admin` | `123456` | 登录后菜单显示"诗词库管理 / 用户管理"，可访问所有 /api/v1/admin/* 接口 |
| **普通用户** | 自己注册 | 自己设 | 进入 `/auth/register` 页面注册，role 自动设为 USER |

> ⚠️ 这是**本地开发专用**账号，密码极弱。正式上线前必须清理。
> 密码通过 Django 内置 set_password（PBKDF2-SHA256 加盐哈希）存储，**严禁明文、严禁 MD5**。
> 如果需要重置管理员账号：`python manage.py seed_admin`（幂等，已存在时仅重设密码）。

---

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

### 🎯 shangfendaji —— M1 登录/注册 + M5 管理员/用户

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

示例：
- `feat(auth): 实现注册接口，参数校验用户名唯一性`
- `feat(challenge): 实现动态关卡随机抽题，每关 5 题且题型去重`
- `docs(spec): 补全接口 #4-8 字段级定义，完成 G9`
- `docs(spec): 补全 G10 JWT 过期时间 24h + 自动刷新 7d`

## 五、安全红线（AI 必须遵守）

1. `.env` **绝对禁止入库** —— Django settings.py 所有密钥从环境变量读取。
2. 密码只存 BCrypt 哈希 —— **严禁明文、严禁 MD5**。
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
