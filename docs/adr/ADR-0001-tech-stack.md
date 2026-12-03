# ADR-0001：技术栈选型

**日期**：2026-12-03
**状态**：已采用
**决策者**：小组投票，组长定稿

## 背景

小组需要为古诗词 Web 平台选择前后端技术栈，约束条件：
- 期末大作业，开发周期 ~2 周
- 课程演示级，单机 SQLite 即可
- 4 人协作，每人独立开发一个模块
- 技术栈必须同时满足：课程所学覆盖 / 社区资料充足 / AI 辅助编程时上下文密度高

## 决策

| 层 | 选型 |
| --- | --- |
| 前端 | **Vue 3** + Vite + Element Plus + Vue Router + Pinia + axios |
| 后端 | **Django** + Django REST Framework |
| 数据库 | **SQLite**（演示期，settings.py 留 `DATABASE_URL` 环境变量开关） |
| 鉴权 | **PyJWT**（而非 Django 内置 session，因为无状态、与 Vue 配合更清晰） |
| M6 时间线 | **纯前端时间线组件**（自研或轻量库），不引入地图库 |

## 弃选与理由

| 候选项 | 弃选理由 |
| --- | --- |
| React / Next.js | 组内 Vue 经验更多；Vite + Element Plus 上手更快 |
| Spring Boot | Java 组内覆盖不足；Django 开发速度更快，ORM 与 Admin 开箱即用 |
| Express / Node.js | 后端语言单一化的好处不如 Django ORM + Admin 的实际效率 |
| MySQL / PostgreSQL | 本地演示 SQLite 无需安装，一键可跑 |
| Leaflet / 高德 / 百度地图 | M6 最终决定纯时间线展示，地图非必须 |
| Django 内置 session | session 需要服务端状态管理，与前后端分离架构冲突 |

## 影响

- 后端 app 按模块拆分：users、poems、challenge、review、poets（5 个 Django app）
- 鉴权通过中间件解析 JWT，payload 写入 `request.user` 风格的上下文
- 诗词种子数据（手工录入）用 Django shell 或管理后台录入，不写 SQL 脚本
- SQLite 在生产/部署时一键切换：`DATABASE_URL=postgres://...`
