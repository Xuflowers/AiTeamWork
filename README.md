# 古诗词平台

AI 辅助编程期末大作业 · 小组项目

> 面向古诗词学习者，提供诗词库管理、闯关练习、复习巩固与诗人生平时间线浏览的一站式 Web 平台。

## 🚀 启动开发（每位组员必读）

**任何 AI 编程必须先读取以下文件，按顺序：**

1. [`DEVELOPMENT.md`](./DEVELOPMENT.md) — **小组开发约定**，含每位成员的 AI 拉取指令、分支命名、提交规范、安全红线
2. [`GLOSSARY.md`](./GLOSSARY.md) — 统一术语，禁止同义词漂移
3. [`docs/技术规范.md`](./docs/技术规范.md) — SPEC v1.0 已冻结（2026-12-03），接口清单 20 条，G9–G14 标注为"开发补全"
4. [`docs/需求文档.md`](./docs/需求文档.md) — 6 模块范围、8 条验收标准
5. [`docs/分工表.md`](./docs/分工表.md) — 真实协作者、模块、分支、SPEC 补全责任
6. [`docs/adr/ADR-0001-tech-stack.md`](./docs/adr/ADR-0001-tech-stack.md) — 技术栈决策记录

> 每位组员在自己的 feature 分支启动 AI 时，直接把 `DEVELOPMENT.md` 第一节里对应自己的段落复制给 AI 即可。

## 技术栈

| 层 | 选型 |
| --- | --- |
| 前端 | Vue 3 + Vite + Element Plus + Vue Router + Pinia + axios |
| 后端 | Django + Django REST Framework |
| 数据库 | MySQL 8.0+，`DATABASE_URL=mysql://user:pass@host:3306/poetry_platform` |
| 鉴权 | PyJWT（密钥 `JWT_SECRET` 环境变量） |

## 功能模块

| 编号 | 模块 | 负责人 | 分支 |
| --- | --- | --- | --- |
| M1 | 登录 / 注册 | shangfendaji | `feature/auth-login` |
| M2 | 诗词库管理 | yefan123123 | `feature/poem-crud` |
| M3 | 闯关模式 | willow-yo | `feature/challenge` |
| M4 | 复习模式 | Xuflowers（组长） | `feature/review` |
| M5 | 管理员 / 用户 | shangfendaji | `feature/admin` |
| M6 | 诗人生平时间线 | Xuflowers（组长） | `feature/poet-timeline` |

## 目录

```text
.
├── DEVELOPMENT.md          # 小组开发约定（AI 入口）
├── GLOSSARY.md             # 统一术语
├── README.md
├── docs/
│   ├── 需求文档.md         # 已冻结 v1.0
│   ├── 技术规范.md         # 已冻结 v1.0（含 G9-G14 开发补全标注）
│   ├── 测试与安全说明.md
│   ├── 分工表.md           # 已冻结 v1.0
│   ├── adr/ADR-0001-*.md   # 架构决策记录
│   └── agents/             # AI 工具链说明
├── frontend/               # Vue 3（待初始化）
├── backend/                # Django（待初始化）
└── .github/
    ├── PULL_REQUEST_TEMPLATE.md
    └── ISSUE_TEMPLATE/
```

## 协作规范

### 分支模型

| 分支 | 用途 | 规则 |
| --- | --- | --- |
| `main` | 稳定可演示版本 | 只允许从 `develop` 通过 PR 合入；规则集保护，禁止直推/强推 |
| `develop` | 日常集成分支 | 功能分支合并到这里 |
| `feature/<模块>-<简述>` | 单个功能开发 | 例：`feature/auth-login`、`feature/challenge` |
| `fix/<简述>` | 缺陷修复 | 例：`fix/jwt-expired-early` |

### 提交信息规范

格式：`type(scope): 中文描述`

| type | 含义 |
| --- | --- |
| feat | 新功能 |
| fix | 修复缺陷 |
| docs | 文档（含 SPEC 补全） |
| style | 格式调整 |
| refactor | 重构 |
| test | 测试 |
| chore | 构建、依赖、配置 |

示例：
- `feat(auth): 实现注册接口，校验用户名唯一性`
- `feat(challenge): 实现动态关卡随机抽题，5 题题型去重`
- `docs(spec): 补全接口 #4-8 字段级定义，完成 G9`
- `docs(spec): 补全 G10 JWT 过期 24h + 自动刷新 7d`

### 开发流程

1. `git clone` → `git checkout develop` → `git pull`
2. `git checkout -b feature/<模块>-<简述>`（分支名与分工表一致）
3. 启动 AI 编程，粘贴 `DEVELOPMENT.md` 里自己的段落
4. AI 按模块边界编写代码，禁止跨目录改动他人模块
5. 小步提交，按功能点 commit
6. push 分支 → 发 PR 到 `develop`
7. 至少 1 名其他组员 review 后合并
8. 合入 develop 后，在 SPEC 中把对应"开发补全"章节更新为"已实现"（同次 PR）

## 安全约定

- `.env` / 密钥 / token / 真实姓名学号 → **严禁入库**，提交前自查暂存区
- 密码只用 `BCryptSHA256PasswordHasher` 加盐哈希，禁止明文 / MD5；settings.py 首位 hasher，`poetry add bcrypt` 已加入
- SQL 一律 Django ORM，禁止字符串拼接
- 后端逐接口做角色校验，不能只靠前端隐藏菜单
- 演示数据必须脱敏

## 远程仓库

GitHub: https://github.com/Xuflowers/AiTeamWork
