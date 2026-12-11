# AI 前端 50301 降级分支 — 测试报告（返工版）

> 任务：issue #52（父 SPEC #51，v1.5 T2.1 的 50301 部分）
> 分支：`ticket/52-ai-degraded`（基于集成分支 `v1.5-ai-frontend`）
> 日期：2026-12-11
> 改动文件：`frontend/src/api/request.js`（`git diff develop --numstat` = `52 1`，即 +52/−1）
> 新增文件：`frontend/scripts/verify-ai-degraded.mjs`（+247）、`frontend/scripts/build-probe.mjs`（+229）

改动行数说明：初版是 `18 1`（+18/−1）。本版在初版基础上补了断网降级与成功拦截器
的 50301 兜底，`request.js` 变成 `52 1`。文件从 develop 的 52 行长到 103 行
（52 − 1 + 52 = 103，与 numstat 对得上）。

---

## 零、本版相对初版的更正

初版报告被 code review 指出四处问题，本版逐条更正，**原文中站不住的部分已删除，不保留**：

| 初版问题 | 本版处理 |
| --- | --- |
| 行数写「+17 行」，实际 `18 1` | 已改为与 `git diff develop --numstat` 一致的实测值（见文件头） |
| §三 第 4 行用**自写对象**证明 `{status:200, data:{code:50301}}` 命中 `AI_UNAVAILABLE` | **该结论是错的，已删除**。HTTP 200 的响应由**成功**拦截器先处理，初版那行根本没走错误拦截器。本版用真实 axios 链路重测，见 §三 第 2 项 |
| 断网时显示「网络错误」却标 ✅，与规格 L28 矛盾 | 已**改代码**：AI 请求在断网时也显示「AI 助手暂不可用」，见 §1.3 |
| §五 三个环境问题塞进本票报告 | 已移出，改为 §七 ② 三行摘要指向 |

---

## 一、改动内容

### 1.1 业务码分支（初版已有）

在错误拦截器里为业务码 `50301` 加一条独立分支，**先于** `401` 判断：

```js
if (err.response?.data?.code === CODE_AI_UNAVAILABLE) {
  ElMessage.error('AI 助手暂不可用')
} else if (err.response?.status === 401) { ... }
```

### 1.2 成功拦截器的 50301 兜底（本版新增）

初版只在错误拦截器里认 `50301`。但 axios 的成功拦截器会先接住所有 HTTP 2xx，
所以「网关把状态改成 2xx、业务码仍是 50301」这种形态会掉进 `body.code !== 0`
的通用分支，弹出后端 message。本版在成功拦截器里也认这个业务码，文案与清登录态
口径与错误拦截器一致：

```js
if (body.code === CODE_AI_UNAVAILABLE) {
  ElMessage.error(MSG_AI_UNAVAILABLE)
  return Promise.reject(body)
}
```

这条不是猜测：`request.js` 的原有注释已写明「HTTP 状态只是当前恰好一一对应，
未来若加网关层可能变化」，而 SPEC #51 也要求「识别依据用**业务码**，而不是只看
HTTP 状态」。初版实际上还是只在 HTTP 503 时生效，等于没落实这条要求。

### 1.3 断网降级（本版新增，对应规格 L28）

规格 L28：「断开本机网络后点 AI 按钮，**同样显示「AI 助手暂不可用」**，页面不白屏」

**方案选择：方案 A —— 按请求路径识别 AI 请求，仅对 AI 请求做特殊处理。**

理由：

- **方案 B（保留「网络错误」并把验收改成 ❌）** 只是把不符合规格这件事写进报告，
  用户看到的仍然是规格明确要求改掉的那句话。规格不是"做不到就算了"的建议，能改就该改。
- **方案 C 之类的全局改文案**会把所有接口的网络错误都改成「AI 助手暂不可用」，
  对诗词库、闯关等接口是明显的错误提示，属于误伤。
- 方案 A 能在**不误伤**的前提下真正满足规格：只有 `err.response` 不存在
  （断网 / 连接被拒 / 前端超时）**且** 请求路径是 AI 接口时，才说 AI 的话。

实现要点：

```js
function isAiRequest(config) {
  const path = String(config?.url || '').split(/[?#]/)[0]
  return /(^|\/)ai\//.test(path)
}
...
} else if (!err.response && isAiRequest(err.config)) {
  ElMessage.error(MSG_AI_UNAVAILABLE)
} else {
  ElMessage.error(err.message || '网络错误')
}
```

三条不误伤的约束：

1. `!err.response` —— 只有「压根没拿到 HTTP 响应」才走这条。有响应的错误
   （400/401/403/500…）仍按原分支处理。
2. 路径正则 `(^|\/)ai\/` 要求 `ai/` 是一个完整的路径段，`/paint/1`、`/mail/2`
   不会被误判；先剥掉 query/hash，`/poems?q=ai/explain` 也不会误判。
3. 放在 `401`/`403` 之后 —— 这两个分支需要 `err.response` 存在，与断网互斥，
   顺序不影响行为，但让优先级一目了然。

**没有改 `ReviewPlay.vue` 一行代码**（票面要求），文案改善由拦截器自动带来。

---

## 二、证据一：真实 axios 链路验证

`DEVELOPMENT.md:144` 要求附带**原始**测试证据。初版用自写对象模拟 axios 错误，
测的是复刻品而非 shipped 代码，本版改用真实链路。

脚本：`frontend/scripts/verify-ai-degraded.mjs`

- 直接 `import` 真实的 `src/api/request.js`，**被验证的拦截器逻辑一行不改**；
- 只把三样「非被验证逻辑」在模块解析层换成桩：`element-plus` 的 `ElMessage`
  （收集弹出的文案）、`@/router`（记录跳转）、`@/stores/user`（记录是否清登录态）。
  用的是 Node 自带的 `module.registerHooks`，不打包、不复制源码；
- 起一个真实的本机 HTTP 服务，让 axios 走真实 TCP 往返，拿到真实的
  `err.response` / `err.config`；
- 「断网」用**真实 ECONNREFUSED**（连 `127.0.0.1:9`）与**真实超时**（服务端不响应）
  构造，不是手写的错误对象。

### 2.1 原始输出

```
$ node scripts/verify-ai-degraded.mjs

真实 axios 链路验证 —— frontend/src/api/request.js（shipped 拦截器，未改写）

#   用例                                                              结果
----------------------------------------------------------------------------------
1   HTTP 503 + code 50301 → 提示「AI 助手暂不可用」                           PASS
2   HTTP 503 + code 50301 → 未清登录态、未跳登录页                             PASS
3   HTTP 503 + code 50301 → 仍然 reject（调用方可恢复按钮）                     PASS
4   HTTP 200 + code 50301 → 提示「AI 助手暂不可用」（成功拦截器分支）                  PASS
5   HTTP 200 + code 50301 → 未清登录态、未跳登录页                             PASS
6   断网（连接被拒）点 AI 按钮 → 提示「AI 助手暂不可用」                                 PASS
7   断网点 AI 按钮 → 未清登录态、未跳登录页                                         PASS
8   断网点 AI 按钮 → 仍然 reject，页面不会白屏                                    PASS
9   AI 请求前端超时 → 提示「AI 助手暂不可用」                                       PASS
10  非 AI 接口断网 → 不显示 AI 文案（未误伤）                                      PASS
11  断网时 /paint/1 → 不显示 AI 文案（路径判定不误伤）                               PASS
12  断网时 /poems?q=ai/explain → 不显示 AI 文案（路径判定不误伤）                    PASS
13  断网时 /mail/2 → 不显示 AI 文案（路径判定不误伤）                                PASS
14  401 → 提示「登录已过期，请重新登录」并清登录态、跳登录页                                 PASS
15  403 → 提示「无权限访问」，不动登录态                                           PASS
16  500 + code 50001 → 不显示 AI 文案（既有 else 分支未受影响）                    PASS
17  AI 正常响应 → 解包出 data，且不弹任何提示                                      PASS
----------------------------------------------------------------------------------
17/17 PASS, 0 FAIL

ReviewPlay.vue AI 讲解按钮在 503+50301 下的提示文案：AI 助手暂不可用
```

### 2.2 这套证据不是空跑：换回改动前的代码会失败

把 `request.js` 换回改动前（`5cd8a98`）的版本再跑同一脚本：

```
1   HTTP 503 + code 50301 → 提示「AI 助手暂不可用」                           FAIL
6   断网（连接被拒）点 AI 按钮 → 提示「AI 助手暂不可用」                                 FAIL
9   AI 请求前端超时 → 提示「AI 助手暂不可用」                                       FAIL
14/17 PASS, 3 FAIL
ReviewPlay.vue AI 讲解按钮在 503+50301 下的提示文案：Request failed with status code 503
```

失败的三条正是本次改动新增的行为，说明断言确实咬住了被测代码。

---

## 三、证据二：六种输入形态的判定（真实链路）

| # | 输入形态 | 由哪个拦截器接住 | 用户看到的文案 | 是否正确 |
| --- | --- | --- | --- | --- |
| 1 | HTTP 503 + `code:50301`（当前后端形态） | 错误拦截器 | AI 助手暂不可用 | ✅ |
| 2 | HTTP 200 + `code:50301`（网关改状态的形态） | **成功拦截器** | AI 助手暂不可用 | ✅ |
| 3 | HTTP 401 + `code:40101` | 错误拦截器 | 登录已过期，请重新登录 + 清登录态跳转 | ✅ |
| 4 | HTTP 403 + `code:40301` | 错误拦截器 | 无权限访问 | ✅ |
| 5 | 无响应（断网 / 连接被拒）+ AI 路径 | 错误拦截器 | AI 助手暂不可用 | ✅ |
| 6 | 无响应 + 非 AI 路径 | 错误拦截器 | 网络错误（axios 原文） | ✅ |

**第 2 行是本版相对初版的关键更正**：初版声称该形态走错误拦截器的新分支，
这是错的。HTTP 2xx 会被成功拦截器先接住，初版那个分支根本执行不到。
本版在成功拦截器里补了对应的业务码分支，该形态才真正得到「AI 助手暂不可用」。

第 6 行是断网方案 A 的边界：非 AI 接口断网仍是「网络错误」，没有被误伤。

---

## 四、构建与回归

### 4.1 前端构建 —— 未能执行 `npm run build`（沙箱限制）

**如实说明：本会话的沙箱禁止 `stdio: 'pipe'` 的子进程，`npm run build` 跑不起来。**

```
$ npm run build
error during build:
Error: spawn EPERM
    at ensureServiceIsRunning (...\node_modules\esbuild\lib\main.js:1975:29)
    at build (...\node_modules\esbuild\lib\main.js:1873:26)
    at bundleConfigFile (...\node_modules\vite\dist\node\chunks\dep-BK3b2jBa.js:66845:20)
    at loadConfigFromFile (...\node_modules\vite\dist\node\chunks\dep-BK3b2jBa.js:66815:19)
```

已核实这是沙箱边界而非代码问题：

```
$ node -e "const cp=require('child_process'); cp.spawnSync(process.execPath,['-e','0'],{encoding:'utf8'})"
status null err EPERM out undefined
```

`stdio:'pipe'` 被拒；`stdio:'ignore'` / `'inherit'` 正常。esbuild 的服务进程
（`stdio: ["pipe","pipe","inherit"]`）正好需要被拒的那一种。

**替代验证：`frontend/scripts/build-probe.mjs`**

用 rollup + `@vitejs/plugin-vue` 走同一条 SFC 编译链，全程在进程内完成、
不 spawn 子进程，编译整条依赖图并断言目标文件确实进了产物：

```
$ node scripts/build-probe.mjs

ROLLUP BUILD OK — 12 chunk(s), 1580 module(s), 3521.6 kB
src/api/request.js 已编译进依赖图：YES
SFC 脚本 + 模板 + 全部 import 均已编译（样式块按文件头 §说明 短路）
```

与 `vite build` 的差异（脚本文件头也写明了）：样式块短路成空模块、不做代码分割
与压缩、模块解析用手写解析器对齐 browser 条件。**这些差异不影响「代码能否编译」
这个结论**，但它不等于 `npm run build` 通过。合并前应在无沙箱环境补跑一次
`npm run build`。

### 4.2 后端全量回归

```
$ cd backend && python manage.py test --noinput
Found 186 test(s).
...
Ran 186 tests in 93.088s

OK
Destroying test database for alias 'default'...
```

**186 用例全绿，与 v1.5 之前的基线一致，未被破坏。**

注意：这 186 个不含 AI 模块 —— `backend/ai/tests.py` 是空模板，`ai/` 模块零测试
覆盖。这一点已在 SPEC #51 记录，本票不负责补。

---

## 五、验收对照

| # | 票面验收项 | 结果 | 说明 |
| --- | --- | --- | --- |
| 1 | Key 缺失时提示「AI 助手暂不可用」 | ⚠️ **阻塞** | 分支逻辑已用真实链路验证正确（§二 第 1 项），但端到端演示被**上游路由缺 `ai/` 前缀**阻断（§七 ①），请求到不了 50301 |
| 2 | 不跳登录页、令牌未清除 | ✅ | §二 第 2、5、7 项：真实链路下 `logout` 调用次数与 `router.push` 次数均为 0 |
| 3 | 之后继续用其它功能正常 | ✅ | 后端 186 用例全绿；且 §二 第 10–13 项证明非 AI 接口的行为未被改动 |
| 4 | 断网时显示「AI 助手暂不可用」、不白屏 | ✅ | §二 第 6–8 项：真实 ECONNREFUSED 与真实超时两种断网形态均显示该文案，且仍 reject 不白屏 |
| 5 | 401 行为未破坏 | ✅ | §二 第 14 项：清登录态 + 跳登录页均照旧 |
| 6 | 403 行为未破坏 | ✅ | §二 第 15 项 |
| 7 | 未登录访问仍按既有逻辑 | ✅ | 该路径未改动；路由守卫与后端鉴权均不涉及本次改动 |
| 8 | 改动前后同一按钮文案对比 | ✅ | 见下 §六 |

**关于第 1 项**：不能标 ✅。代码层面正确，但「清空 Key 点按钮看到人话」这个
用户视角的端到端效果现在演示不出来，原因是上游路由缺前缀，不是本分支的问题。
路由修复后应补一次浏览器实测。

---

## 六、验收项 8：改动前后同一按钮的文案对比

对比对象是 `ReviewPlay.vue` 的 AI 讲解按钮 —— 它发出的是
`request.post('/ai/explain', { poem_id, question_type: 'fill' })`，
下面两条用的就是**同一个请求**、**同一个真实 axios 链路**，只换 `request.js` 的版本：

| 版本 | 按钮弹出的文案 | 数据来源 |
| --- | --- | --- |
| 改动前（`5cd8a98`） | `Request failed with status code 503` | §二 2.2 原始输出 |
| 改动后（本分支） | `AI 助手暂不可用` | §二 2.1 原始输出末行 |

这满足票面「改动前后同一按钮的提示文案对比」的要求。**但它不是浏览器截图** ——
截图需要路由修复后才能拍（§七 ①）。

---

## 七、阻塞与归属说明

### ① 后端 AI 路由缺 `ai/` 前缀（阻塞验收项 1）

`ai/urls.py` 注册的是 `path('status', ...)`，挂载在 `api/v1/` 下。用 Django 的
URL resolver 实测（不依赖跑服务）：

```
$ python -c "from django.urls import resolve; resolve('/api/v1/ai/status')"
/api/v1/status           -> ai.views.view
/api/v1/ai/status        -> 404 (no route)
/api/v1/explain          -> ai.views.view
/api/v1/ai/explain       -> 404 (no route)
```

而 SPEC §4.2/§4.5 定义与前端 `ReviewPlay.vue:261` 调用的都是 `/ai/explain`。
**`ai/` 是组长目录，按禁越界规则本票不动。** 修复只需一行，另行开 issue 处理。

### ② 三行摘要：不在本票范围的环境/归属问题

以下三项均为**他人归属**，已从本报告正文移出，另行开 issue：

1. 本地 venv 缺 `requests`，后端起不来（`ai/client.py` 顶层 import 所致）。
2. `ai_explanations` 表未迁移，`#26` 直接 500 而非 50301。
3. `ai/urls.py` 缺 `ai/` 前缀，前端 AI 按钮必然 404（见上 ①）。

---

## 八、诚实结论

**代码改动正确且已验证**：真实 axios 链路下 17 条断言全绿；换回旧代码后
本次新增的三条行为会失败，证明断言有效；后端 186 用例全绿。

**两项限制如实记录**：

1. `npm run build` **在本会话沙箱内跑不了**（`spawn EPERM`，esbuild 需要
   `stdio:'pipe'`）。已用进程内的 rollup 探针替代并确认目标文件进了产物，
   但这不等于 `npm run build` 通过，合并前需在无沙箱环境补跑。
2. 验收项 1 的**浏览器端到端演示**被上游路由缺前缀阻断，只能标注「阻塞于路由修复」，
   不标通过。验收项 8 的文案对比已用真实链路给出，但不是截图。

**本票可以合并**（改动正确、无副作用、未触碰任何后端文件），但上述两项需在
路由修复后补一次真实浏览器实测。
