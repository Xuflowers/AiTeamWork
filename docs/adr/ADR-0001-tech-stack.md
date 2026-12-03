# ADR-0001：技术栈选型

**日期**：2026-12-03
**状态**：已采用
**决策者**：小组投票，组长定稿

## 背景

小组需要为古诗词 Web 平台选择前后端技术栈，约束条件：
- 期末大作业，开发周期 ~2 周
- 课程演示级，使用 MySQL 8.0+（课程环境已有）
- 4 人协作，每人独立开发一个模块
- 技术栈必须同时满足：课程所学覆盖 / 社区资料充足 / AI 辅助编程时上下文密度高

## 决策

| 层 | 选型 |
| --- | --- |
| 前端 | **Vue 3** + Vite + Element Plus + Vue Router + Pinia + axios |
| 后端 | **Django** + Django REST Framework |
| 数据库 | **MySQL 8.0+**（生产与演示一致；settings.py 用 `DATABASE_URL` 环境变量连接） |
| 鉴权 | **PyJWT**（而非 Django 内置 session，因为无状态、与 Vue 配合更清晰） |
| M6 时间线 | **纯前端时间线组件**（自研或轻量库），不引入地图库 |

## 弃选与理由

| 候选项 | 弃选理由 |
| --- | --- |
| React / Next.js | 组内 Vue 经验更多；Vite + Element Plus 上手更快 |
| Spring Boot | Java 组内覆盖不足；Django 开发速度更快，ORM 与 Admin 开箱即用 |
| Express / Node.js | 后端语言单一化的好处不如 Django ORM + Admin 的实际效率 |
| SQLite | 演示期虽可免安装，但课程环境已有 MySQL，统一技术栈比部署便捷更重要 |
| Leaflet / 高德 / 百度地图 | M6 最终决定纯时间线展示，地图非必须 |
| Django 内置 session | session 需要服务端状态管理，与前后端分离架构冲突 |

## 影响

- 后端 app 按模块拆分：users、poems、challenge、review、poets（5 个 Django app）
- 鉴权通过中间件解析 JWT，payload 写入 `request.user` 风格的上下文
- 诗词种子数据（手工录入）用 Django shell 或管理后台录入，不写 SQL 脚本
- Django 依赖 `mysqlclient` 或 `PyMySQL`；建库命令：`CREATE DATABASE poetry_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;`
