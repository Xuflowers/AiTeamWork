# M1 登录注册 + M5 管理员 — To Spec & Ticket 归档

> 归档日期：2026-12-10
> 模块负责人：**shangfendaji（副组长）**
> 后端 App：`users/`
> 前端页面：`src/views/auth/` + `src/views/admin/`

---

## 一、需求文档摘录（docs/需求文档.md）

| F 编号 | 内容 | 对应 M1/M5 |
|---|---|---|
| F1 注册 | 用户提供用户名（3-30 字符）、密码（6-128 字符）、确认密码 | ✅ |
| F2 登录 | 用户名 + 密码，返回 JWT token + 用户基本信息（role, status） | ✅ |
| F3 登出 | 前端清除 token | ✅ |
| F9 管理员管理 | 查看用户列表、启停账号 | ✅ |

**Out of Scope（明确不做）**：密码找回、邮箱验证、多因子认证、管理员新增用户接口（Issue #23 方案 A 裁掉）

---

## 二、SPEC 接口清单（docs/技术规范.md）

| # | 方法 | 路径 | 权限 | 关键字段 |
|---|---|---|---|---|
| **#1** | POST | `/api/v1/auth/register` | 公开 | username, password, confirm_password, role |
| **#2** | POST | `/api/v1/auth/login` | 公开 | username, password → 返回 `{token, user:{id, username, role, status}}` |
| **#3** | POST | `/api/v1/auth/logout` | 登录 | 无参数，前端清 token |
| **#20** | GET | `/api/v1/admin/users` | 管理员 | 分页返回 `[{id, username, role, status, created_at}]` |
| **#21** | PATCH | `/api/v1/admin/users/{id}/status` | 管理员 | body: `{status: "ACTIVE" | "DISABLED"}` |

## 三、数据模型

```python
# backend/users/models.py
class UserProfile(models.Model):
    user = models.OneToOneField(auth.User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(choices=[('ADMIN','管理员'),('USER','普通用户')], default='USER')
    status = models.CharField(choices=[('ACTIVE','活跃'),('DISABLED','已禁用')], default='ACTIVE')
```

- **密码哈希**：BCryptSHA256PasswordHasher（settings.py 首位）
- **JWT**：HS256，单令牌，`JWT_EXPIRE_HOURS` 默认 24 小时；未实现 refresh token 与中途续期（G10 过期已实现，G11 黑名单本期不建）

---

## 四、关联 Ticket / Issue

| Issue | 标题 | 状态 | 负责人 |
|---|---|---|---|
| **#1** | 配置 issue tracker 与领域文档约定 | ✅ closed | shangfendaji |
| **#9** | Poetry 迁移 + 演示管理员种子 | ✅ closed | shangfendaji |
| **#20** | T5 管理员用户列表后端接口 | ✅ closed | shangfendaji |
| **#21** | T5 管理员启停接口 | ✅ closed | shangfendaji |
| **#22** | T4 前端登录注册闭环 PR | ✅ merged | shangfendaji |
| **#23** | M5 是否需要新增用户 + 搜索筛选 | ✅ closed（组长裁定 Option A，范围缩减） | shangfendaji |
| **#29** | fix/public-nav-skeleton（M1 三个 bug：非管理员显示管理员权限、登出不清侧栏、未登录公共页缺骨架） | ✅ merged | shangfendaji |
| **#30** | T6 前端管理员用户管理页 | ✅ merged | shangfendaji |

## 五、Git Commit 证据

| Hash | 日期 | 分支 | 内容 |
|---|---|---|---|
| `ba0a0c8` | 2026-12-03 | feature/auth-login | merge: feature/auth-login (T1 UserProfile + T2 注册 + T3 JWT登录) → main |
| `1cbe7aa` | 2026-12-03 | feature/admin | merge: feature/admin (T5 管理员列表 + 启停接口) → main |
| `eb9e929` | 2026-12-04 | feature/admin-frontend | PR #30 → merged（T6 前端管理员页） |
| `90c317b` | 2026-12-04 | feature/fix/public-nav-skeleton | PR #29 → merged（修复三个 M1 bug） |
| `2b8d958` | 2026-12-03 | feature/auth-frontend | PR #22 → merged（T4 前端登录注册闭环） |

## 六、测试覆盖（users 43 tests 全绿）

| 类 | 覆盖 |
|---|---|
| RegisterViewTest | 正常注册 / 重复用户名 / 密码不一致 / 边界长度 / 空字段 |
| LoginViewTest | 正常登录 / 密码错误 / 不存在用户 / 返回 token+role |
| LogoutViewTest | 正常登出 / 未登录登出 |
| AdminUserListViewTest | 管理员列表 / 非管理员禁止 / 分页 |
| AdminUserStatusViewTest | 正常启停 / 非管理员禁止 / 改不存在用户 |
| AuthIntegrationTest | 注册→登录→访问受保护接口→登出 端到端 |

---

## 七、实现要点（"为什么这样做"）

1. **UserProfile(OneToOne) 而非 CustomUser** — 避免 Django 内置 auth.User 的迁移锁定问题，改动成本最低（ADR-0001）
2. **BCryptSHA256 而非 PBKDF2** — 原因为硬件加速 + 抗彩虹表，settings.py 首位声明
3. **register 接口自动 ACTIVE** — 不需要管理员审批，Issue #23 没要求审批流程
4. **status=DISABLED 用户登录返回 403** — LoginView 末尾检查 `profile.status`
