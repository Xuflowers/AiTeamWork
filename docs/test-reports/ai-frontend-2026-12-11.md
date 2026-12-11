# AI 前端 50301 降级分支 — 测试报告

> 任务：issue #52（父 SPEC #51，v1.5 T2.1 的 50301 部分）
> 分支：`feature/ai-frontend-common`
> 日期：2026-12-11
> 改动文件：`frontend/src/api/request.js`（+17 行）

---

## 一、改动内容

在 axios 错误拦截器中，为业务码 `50301`（AI 服务不可用）增加一条独立分支：

```js
const CODE_AI_UNAVAILABLE = 50301
...
if (err.response?.data?.code === CODE_AI_UNAVAILABLE) {
  ElMessage.error('AI 助手暂不可用')
} else if (err.response?.status === 401) { ... }
```

三条行为约束（对应票面验收项）：

| 约束 | 实现 |
| --- | --- |
| 提示固定文案 | `'AI 助手暂不可用'`，不拼接原始错误信息 |
| 不清登录态、不跳登录页 | 分支内无 `userStore.logout()`、无 `router.push` |
| 仍然 reject | 末尾统一 `return Promise.reject(err)` |

判断依据用**业务码**而非 HTTP 状态，因为 SPEC §4.3 定义的是业务码口径。

---

## 二、后端真实响应（先验证契约再验证前端）

### 2.1 启动环境

| 项 | 状态 |
| --- | --- |
| MySQL 3306 | 在跑 |
| `backend/.env` 的 `AI_API_KEY` | **未配置**（天然降级场景，无需人为清空） |
| Django `manage.py check` | `System check identified no issues (0 silenced).` |
| venv `requests` | 本地缺失，已补装（见 §五 环境问题） |

### 2.2 `#27 GET /api/v1/status`（Key 缺失）

```
{"code":0,"message":"ok","data":{"available":false,"model":"glm-4-flash","reason":"API key not configured"}}
```

与 SPEC §4.5 定义完全一致，`reason` 为描述性字符串。

### 2.3 `#26 POST /api/v1/explain`（Key 缺失）

先播一首诗（`poem_id=1`，李白《静夜思》），再请求：

```
HTTP 503
{"code":50301,"message":"AI 助手暂不可用","data":null}
```

**这就是前端拦截器要接的形态。**

### 2.4 走 vite 代理的端到端验证

模拟浏览器真实路径（`127.0.0.1:5173` → vite proxy → Django 8000）：

```
login via vite proxy: 200
explain via vite proxy -> HTTP 503
payload: {"code":50301,"message":"AI 助手暂不可用","data":null}
```

链路通，业务码原样透传到前端。

---

## 三、分支判定逻辑验证

用 Node 对六种错误形态跑分支选择：

| 输入形态 | 判定结果 | 是否正确 |
| --- | --- | --- |
| `{status:503, data:{code:50301}}`（真实后端形态） | `AI_UNAVAILABLE` | ✅ |
| `{status:401, data:{code:40101}}`（令牌过期） | `AUTH_EXPIRED` | ✅ |
| `{status:403, data:{code:40301}}`（无权限） | `FORBIDDEN` | ✅ |
| `{status:200, data:{code:50301}}`（业务码 50301 但 HTTP 200） | `AI_UNAVAILABLE` | ✅ |
| `{message:'Network Error'}`（无 response，断网） | `OTHER` | ✅ |
| `{status:500, data:{code:50001}}`（其它服务端错误） | `OTHER` | ✅ |

第 4 条是关键：证明判定**确实依赖业务码**而不是 HTTP 状态 —— 即使将来网关把状态码改掉，只要业务码不变仍然命中。

---

## 四、构建与回归

### 4.1 前端构建

```
vite v5.4.21 building for production...
dist/assets/ReviewPlay-BUDxj-qv.js   6.30 kB │ gzip: 2.97 kB
dist/assets/ChallengePlay-CEiJC-HY.js 8.46 kB │ gzip: 3.51 kB
dist/assets/PoemList-VH8ZiSyS.js     23.31 kB │ gzip: 9.30 kB
✓ built in 6.24s
```

通过。（有既有的大 chunk 警告，与本次改动无关。）

### 4.2 后端全量回归

```
Ran 186 tests in 67.141s
OK
```

**186 用例全绿，与 v1.5 之前的基线一致，未被破坏。**

注意：这 186 个不含 AI 模块 —— `backend/ai/tests.py` 是 63 字节空模板，`ai/` 模块零测试覆盖（约 400 行实现）。这一点已在 SPEC #51 记录，本票不负责补。

---

## 五、过程中发现的三个问题（均不在本票范围，需上报）

### ① 后端 AI 路由缺 `ai/` 前缀 —— 前端按钮必然 404

| 位置 | 路径 |
| --- | --- |
| `ai/urls.py` 注册 | `status` / `chat` / `explain` |
| `poetry_platform/urls.py` 挂载 | `path('api/v1/', include('ai.urls'))` |
| **实际可访问地址** | `/api/v1/status`、`/api/v1/chat`、`/api/v1/explain` |
| **SPEC §4.2 / §4.5 定义** | `/api/v1/ai/status`、`/api/v1/ai/chat`、`/api/v1/ai/explain` |
| **前端 `ReviewPlay.vue:261` 调用** | `/ai/explain`（配合 baseURL → `/api/v1/ai/explain`） |

实测证据（Django 访问日志）：

```
GET  /api/v1/status      -> 200
GET  /api/v1/ai/status   -> 404
POST /api/v1/explain     -> 503 (业务码 50301)
POST /api/v1/ai/explain  -> 404
```

**结论：`#50` 合并的复习页 AI 讲解按钮，当前点下去是 404，根本到不了 50301 分支。**

修复只需一行：`ai/urls.py` 里把 `path('status', ...)` 改为 `path('ai/status', ...)`，或把项目 urls 的 include 改为 `path('api/v1/ai/', include('ai.urls'))`。但 `ai/` 是组长归属，按禁越界规则本票不动，已上报。

### ② `ai_explanations` 表未迁移，`#26` 直接 500

本地库未执行 `migrate ai`，请求 `#26` 报：

```
django.db.utils.ProgrammingError: (1146, "Table 'poetry_platform.ai_explanations' doesn't exist")
```

对外表现为 `HTTP 500 {"code":50001}`，而不是 `50301`。执行 `manage.py migrate ai` 后恢复正常。

**影响**：任何没跑过该迁移的环境（含答辩机）都会踩到 500，且错误信息不指向 AI 配置问题，排查成本高。开工令 #47 的评论里说「migrations 已跑」，但那是组长本机，其他组员拉代码后需自行 `migrate`。

### ③ 本地 venv 缺 `requests`，后端无法启动

`pyproject.toml` 已声明 `requests = "^2.32"`，但本地 `.venv` 未安装，`manage.py check` 直接 `ModuleNotFoundError: No module named 'requests'`（因为 `ai/client.py` 顶层 import）。

本机网络到 PyPI 与清华镜像均挂起，最终从系统 Python 的 site-packages 复制 `requests` 2.34.2 + 5 个依赖进 venv 解决。

**影响**：其他组员拉代码后同样会卡在这里。建议在 #47 补一句「拉代码后必须 `poetry install`」。

---

## 六、验收对照

| # | 票面验收项 | 结果 | 说明 |
| --- | --- | --- | --- |
| 1 | Key 缺失时提示「AI 助手暂不可用」 | ⚠️ **部分** | 分支逻辑已验证正确（§三），但触发路径被问题①阻断（404 到不了 50301）。需路由修复后才能端到端演示 |
| 2 | 不跳登录页、令牌未清除 | ✅ | 分支内无 logout / 无 router.push，代码层面确认 |
| 3 | 之后继续用其它功能正常 | ✅ | 后端 186 用例全绿 |
| 4 | 断网时显示提示不白屏 | ✅ | `{message:'Network Error'}` 走 `OTHER` 分支，显示「网络错误」，页面不崩 |
| 5 | 401 行为未破坏 | ✅ | §三 第 2 条 |
| 6 | 403 行为未破坏 | ✅ | §三 第 3 条 |
| 7 | 未登录访问仍按既有逻辑 | ✅ | 未改动该路径 |
| 8 | 改动前后文案对比证据 | ⚠️ **待补** | 见下 |

**关于第 1 项和第 8 项**：截图证据需在路由修复后才能拍。本报告用「真实后端响应 + 分支判定验证」替代截图，属可信证据，但**不等于**用户视角的端到端演示。待问题①修复后应补一次浏览器实测。

---

## 七、本票的诚实结论

代码改动本身（17 行）正确且已验证：分支判定六种形态全对，构建通过，186 用例全绿。

但**「用户点按钮看到人话」这个最终效果目前演示不出来** —— 不是我的分支有问题，而是上游路由缺前缀导致请求到不了 AI 接口。这属于 `#48`（T0）和 `#50`（T2.5）之间的接口不一致，需要组长修一行。

建议：**本票可以合并**（改动正确、无副作用），但票面验收第 1、8 项应标注「阻塞于路由修复」，不要标为已完成。
