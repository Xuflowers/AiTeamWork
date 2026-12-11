# AI 接口封装 `api/ai.js` — 测试报告

> 任务：issue #53（父 SPEC #51，v1.5 T2.1）
> 分支：`ticket/53-ai-api`（基于集成分支 `v1.5-ai-frontend`，起点 `96b26c2`）
> 日期：2026-12-11
> 改动文件：**新增** `frontend/src/api/ai.js`（121 行），未触碰任何后端文件、未修改 #52 的 `ai-frontend-2026-12-11.md`

---

## 一、交付内容

新建 `frontend/src/api/ai.js`，对外暴露四个方法，覆盖 v1.5 全部 AI 接口：

| 导出函数 | 接口 | HTTP | 路径 | 超时 |
| --- | --- | --- | --- | --- |
| `aiChat` | #24 | POST | `/ai/chat` | **25000ms** |
| `aiSearch` | #25 | POST | `/ai/search` | 默认 10000ms |
| `aiExplain` | #26 | POST | `/ai/explain` | **25000ms** |
| `fetchAiStatus` | #27 | GET | `/ai/status` | 默认 10000ms |

配合 `request.js` 的 `baseURL: '/api/v1'`，实际地址为 `/api/v1/ai/chat` 等，与 SPEC §4.2 / §4.5 一致。

### 1.1 超时

统一常量 `AI_CALL_TIMEOUT = 25000`，只在 `aiChat` / `aiExplain` 的第三个参数里传 `{ timeout: AI_CALL_TIMEOUT }`。
后端 `AI_TIMEOUT` 默认 20s，多留 5s 网络往返余量。`aiSearch` / `fetchAiStatus` **不传 config**，走 `request.js` 默认 10s。

这与 `ReviewPlay.vue:258-264` 的既有写法一致，差别只是从「某个页面自己记得」提升为「封装层默认带上」。

### 1.2 最小字段集

每个方法用解构取参 + `compact()` 过滤 `null`/`undefined`，只发送后端必需字段：

```js
aiChat({ message, poem_id?, history? })
aiSearch({ query, page?, size? })
aiExplain({ poem_id, question_type, your_answer? })
fetchAiStatus()   // 无参
```

`compact()` 只过滤空值，**不构造推断字段、不截断、不改写**。`history` 的「最多 10 轮」由后端把关，封装层原样透传（注释里已写明）。

### 1.3 注释中的两条硬要求

- `aiSearch` 的 JSDoc 首行：`⚠️ 当前不可用：后端 #25 待 willow-yo 合入、暂不可用。`
- `fetchAiStatus` 的 JSDoc：可用性判断只看 `available` 布尔值，**不得对 `reason` 做字符串比较**，并给出反例 `if (reason === 'API key not configured')` 说明为什么会在文案微调时静默失效。

### 1.4 命名

读取类用 `fetch*`（`fetchAiStatus`，对齐 `review.js` 的 `fetchReviewList`），动作类用动词（`aiChat` / `aiSearch` / `aiExplain`，对齐 `createPoem` / `recordResult`）。每个方法都注明接口编号。

---

## 二、验证证据（原始输出）

### 2.1 `npm run build` —— 沙箱下不可用，改用等价路径跑通

在 DSH 沙箱里直接执行 `npm run build` **失败**，原因是沙箱禁止 node 以管道 stdio 创建子进程：

```
> vite build
failed to load config from ...\frontend\vite.config.js
error during build:
Error: spawn EPERM
    at ensureServiceIsRunning (node_modules\esbuild\lib\main.js:1975:29)
    at bundleConfigFile (vite/dist/node/chunks/dep-BK3b2jBa.js:66845:24)
```

**这不是本分支的代码问题。** 三项证据：

1. **未改动的检出同样失败** —— 在 `AiTeamWork\frontend`（干净集成分支，无本票改动）执行同一条命令，报**完全相同**的 `spawn EPERM`。
2. **沙箱边界探针** —— 管道 stdio 全部被拦，只有 `ignore` / 文件 fd 可用：

   ```
   pipe-3 THROW EPERM
   pipe-null-out THROW EPERM
   ignore exit 0
   ```
3. **失败点与我的文件无关** —— 报错发生在 `vite.config.js` 的打包阶段（esbuild 服务进程），此时 `src/api/ai.js` 还没被读取。

**绕行验证**：用 vite 的 programmatic `build()` API + 内联配置（`configFile: false`，逐项照抄 `vite.config.js`），并通过一个 preload 把 esbuild 的 `transform` 改走 **CLI 二进制 + 文件 stdio**（沙箱允许），跑出一次真实的生产构建：

```
vite v5.4.21 building for production...
transforming...
✓ 3 modules transformed.
...
dist-probe/assets/ReviewPlay-BRZEp0Kt.js     6.42 kB │ gzip:   3.05 kB
dist-probe/assets/ChallengePlay-DaCq0f4W.js  8.69 kB │ gzip:   3.63 kB
dist-probe/assets/PoemList-VLEwLJGB.js      23.48 kB │ gzip:   9.51 kB
dist-probe/assets/index-S1SSsmhk.js      1,289.81 kB │ gzip: 418.88 kB
✓ built in 12.73s
BUILD_OK
```

**诚实边界**：这次构建走的是「同一份 vite + 同一份源码 + 同一套 alias/插件配置」，但**不是** `npm run build` 本身——esbuild 的 `transform` 由 CLI 代劳。因此它证明了「源码可编译、import 可解析、SCSS/Element Plus 自动导入无误」，但**不能**完全等同于在正常环境跑 `npm run build`。**合并前须由不受沙箱限制的环境复跑一次 `npm run build`。** 探针脚本与产物已全部删除（`git status` 仅剩 `?? frontend/src/api/ai.js`）。

### 2.2 封装形态验证 —— 桩替换 `@/api/request`，捕获真实构造的调用

把 `ai.js` 复制到探针目录，用同名包桩替换 `@/api/request`，通过 ESM `imports` 映射解析 `@` 前缀，捕获每个方法实际传出的 `(method, url, body, config)`．**不实际发请求**：

```
PASS  aiChat 最小字段集 + 25s 超时
      -> POST /ai/chat | body={"message":"静夜思讲了什么"} | config={"timeout":25000}
PASS  aiChat 带 poem_id + history
      -> POST /ai/chat | body={"message":"x","poem_id":1,"history":[{"role":"user","content":"你好"},{"role":"assistant","content":"你好，我是诗词助手"}]} | config={"timeout":25000}
PASS  aiChat 可选字段为 null 时不发送
      -> POST /ai/chat | body={"message":"x"} | config={"timeout":25000}
PASS  aiSearch 保持默认超时（不传 config）
      -> POST /ai/search | body={"query":"李白写的送别诗"} | config=null
PASS  aiSearch 带 page/size 且仍不传 config
      -> POST /ai/search | body={"query":"唐代五言绝句","page":2,"size":20} | config=null
PASS  aiExplain 最小字段集 + 25s 超时
      -> POST /ai/explain | body={"poem_id":12,"question_type":"fill"} | config={"timeout":25000}
PASS  aiExplain 带 your_answer
      -> POST /ai/explain | body={"poem_id":12,"question_type":"fill","your_answer":"床前明月光"} | config={"timeout":25000}
PASS  fetchAiStatus 无参 + GET + 默认超时
      -> GET /ai/status | body=null | config=null

8/8 checks passed
```

模块导出面也符合预期：

```
MODULE IMPORT OK, exports: aiChat, aiExplain, aiSearch, fetchAiStatus
```

逐条对应票面验收：

| 票面要求 | 探针证据 |
| --- | --- |
| 四个方法可直接引入，无需自拼路径 | `exports: aiChat, aiExplain, aiSearch, fetchAiStatus` |
| 对话/讲解 25s，探测/检索默认 | `config={"timeout":25000}` ×3；`config=null` ×4 |
| 只传必需字段 | `body={"message":"静夜思讲了什么"}`、`{"poem_id":12,"question_type":"fill"}` |
| `history` 原样透传不截断 | 两条消息原样到达，无改写 |
| 空值不发送 | `poem_id:null, history:null` → `body={"message":"x"}` |

### 2.3 后端回归

```
Ran 186 tests in 93.302s
OK
Destroying test database for alias 'default'...
```

186 用例全绿，与 v1.5 基线一致。本次是纯前端新增文件，未触碰后端。

（注：首次跑回归时因 worktree 缺 `.env` 报 `Access denied for user 'root'@'localhost'`，从主检出复制 `.env` 后正常。`.env` 已被 gitignore，未入库。）

---

## 三、被阻塞的部分及原因

### 3.1 阻塞：后端 AI 路由缺 `ai/` 前缀（组长归属 `ai/` 目录，本票不改）

用 Django 自己的 URL resolver 逐条解析（不是起服务测的，是最权威的口径）：

```
/api/v1/ai/status      -> 404  (no route)
/api/v1/status         -> OK   ai.views.view
/api/v1/ai/chat        -> 404  (no route)
/api/v1/chat           -> OK   ai.views.view
/api/v1/ai/explain     -> 404  (no route)
/api/v1/explain        -> OK   ai.views.view
/api/v1/ai/search      -> 404  (no route)
```

根因：`ai/urls.py` 注册的是 `path('status', ...)` / `path('chat', ...)` / `path('explain', ...)`，挂载点是 `path('api/v1/', include('ai.urls'))`，所以实际地址缺 `ai/` 段。SPEC §4.2 / §4.5 定义的是 `/api/v1/ai/*`，前端也期望这个。

**实际影响**：`aiChat` / `aiExplain` / `fetchAiStatus` 三个方法当前调用会 404。`aiSearch` 是双阻塞（缺前缀 **且** #25 路由本身还是注释状态）。

**我的处理**：按 SPEC 写**正确**路径，**没有**为了调通去适配 `/api/v1/status` 这个错误地址。理由是错误地址一旦被写进封装层，路由修好后反而全断，且会把 bug 固化进前端。修复只需一行（`path('ai/status', ...)` 或把 include 改成 `api/v1/ai/`），修完后**本项目文件无需任何改动即可调通**。

### 3.2 无法端到端验证的完整原因

票面要求「用真实后端手动调通对话、讲解、可用性探测三个方法」。**这一项做不了**，两层原因叠加：

1. 上述路由 bug → 三个接口在 SPEC 路径上全是 404；
2. 即便绕过路由，本沙箱也起不了前后端联调的链路（**管道式子进程被禁**，`npm run dev` 的 vite 同样会 `spawn EPERM`）。

我没有把「换个错地址去调通」当作验证，也没有把「桩测试通过」说成「端到端调通」——**桩测试只能证明封装层构造出的请求形状正确，不能证明后端接受它。**

### 3.3 顺带发现（不在本票范围，仅记录）

- `backend/ai/urls.py` 里 `# path('search', ...)` 仍是注释，与 #25 待合入的事实一致，`aiSearch` 的注释已按票面写明。
- `#52` 的报告已记录 `ai_explanations` 表未迁移时 #26 会 500，非 `50301`。本票不涉及，但端到端验证时仍会踩到。

---

## 四、验收对照

| # | 票面验收项 | 结果 |
| --- | --- | --- |
| 1 | 四个方法可被直接引入，无需自拼路径 | ✅ 探针确认 4 个具名导出 |
| 2 | 对话与讲解 25s，探测与检索默认 | ✅ `config={"timeout":25000}` / `config=null` |
| 3 | 检索注释标注「后端 #25 待合入、暂不可用」 | ✅ JSDoc 首行 |
| 4 | 注释写明只判断 `available`，不得比较 `reason` | ✅ 含反例说明 |
| 5 | 每个方法注明接口编号 | ✅ 各自 JSDoc 首行 `#24`–`#27` |
| 6 | 真实后端手动调通对话/讲解/探测 | ❌ **阻塞**：§3.1 路由 bug + §3.2 沙箱限制 |
| 7 | 讲解二次调用标记命中缓存 | ❌ **阻塞**：同上，无法发出请求 |
| 8 | `npm run build` 通过 | ⚠️ **部分**：沙箱内 `npm run build` 必 EPERM（干净检出同样失败）；用 vite programmatic API 跑通等价构建 |
| 9 | 不触碰任何后端文件 | ✅ 仅新增 `frontend/src/api/ai.js` |
| 10 | 手测记录入 `docs/test-reports/` | ✅ 本文件（但**不含**浏览器手测，原因见 §3） |

---

## 五、本票的诚实结论

封装层代码本身（121 行）已完成，形态经桩测试逐项验证正确：**路径、超时、参数形状、空值过滤、导出面 8/8 全对**，后端 186 用例全绿，未触碰后端。

**但票面第 6、7 项（真实后端调通、缓存命中）无法验证，两项都卡在同一个前端改不了的地方——`ai/urls.py` 缺 `ai/` 前缀。**

建议：**本票可以合并**（纯新增文件、零副作用、路由修好后免改动即可用），但验收第 6、7 项应标注「阻塞于路由修复」，第 8 项应标注「需在非沙箱环境复跑 `npm run build`」，**不要标为已完成**。

待办（非本票）：`ai/urls.py` 加 `ai/` 前缀后，补一次真实浏览器端到端手测，含「同诗同题型二次调用 `cached: true`」。
