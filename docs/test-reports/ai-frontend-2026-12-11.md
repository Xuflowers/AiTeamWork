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

初版报告被 code review 指出四处问题。按 `DEVELOPMENT.md:146`「**失败用例不要删除，修复后保留前后对比**」，**初版的错误结论原样保留在本节左列，右列是修正后的结论**，两者对照呈现，不删原文：

| 初版原文（保留，作为前后对比的反面） | 本版修正后的结论 |
| --- | --- |
| 行数写「+17 行」 | 实测 `git diff develop --numstat` = `18 1`，即 +18/−1。初版是算错了，不是口径不同 |
| §三 第 4 行用**自写对象**证明 `{status:200, data:{code:50301}}` 命中 `AI_UNAVAILABLE` | **该结论是错的，现以对照形式保留**：HTTP 200 的响应由**成功**拦截器先处理，初版那行根本没走错误拦截器。本版用真实 axios 链路重测，见 §三 第 2 项；错误结论与正确结论并列在 §三 |
| 断网时显示「网络错误」却标 ✅，与规格 L28 矛盾 | 已**改代码**：AI 请求在断网时也显示「AI 助手暂不可用」，见 §1.3。旧行为（`Request failed with status code 503` / `网络错误`）作为前后对比保留在 §六 |
| §五 三个环境问题塞进本票报告 | 已移出正文，改为 §七 ② 三行摘要指向 |

> 本节的处理原则：**错误结论不删除**。上表左列是初版的原话，右列是本版实测出来的
> 正确结论。读者能同时看到「当初错在哪」与「现在对在哪」—— 这正是
> `DEVELOPMENT.md:146` 要的前后对比，而不是把出错痕迹抹掉。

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
// request.js —— 显式标记优先，路径兜底次之（v1.5 code review F7 起）
function isAiRequest(config) {
  if (config?.aiRequest === true) return true
  const path = String(config?.url || '').split(/[?#]/)[0]
  return /^\/?ai\//.test(path)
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
2. **优先认显式标记** `config.aiRequest === true`：`src/api/ai.js` 的四个方法全部自带，
   完全不解析路径。
3. 路径兜底仅在**没有标记**时生效，且要求 `ai/` 是路径**开头**那一段
   （`^\/?ai\//`），中间段落不算；先剥掉 query/hash，`/poems?q=ai/explain` 也不误判。

> **F7 返工说明（本版新增）**：初版用的是 `/(^|\/)ai\//`，有两个真问题——
> (a) `/mail/ai/x` 这种路径会被误判；(b) 若后端路由最终保持 `/api/v1/explain`
> （无 `ai/` 段），兜底会**静默失效**。现在标记层把 (b) 彻底解决（标记与路径无关），
> 收紧的正则把 (a) 解决。保留路径兜底的原因只有一个：`ReviewPlay.vue:261` 直接
> `request.post('/ai/explain', ...)`、不走 `ai.js`、不会打标记，而该文件按 #52 票面
> 「不改一行」不能动。它一旦改用 `ai.js`，兜底就不再参与判定。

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
$ node scripts/verify-ai-degraded.mjs     # 或 npm run verify:ai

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
11  断网时 /paint/1（无标记）→ 不显示 AI 文案（路径兜底不误伤）                           PASS
12  断网时 /poems?q=ai/explain（无标记）→ 不显示 AI 文案（路径兜底不误伤）                PASS
13  断网时 /mail/2（无标记）→ 不显示 AI 文案（路径兜底不误伤）                            PASS
14  断网时 /mail/ai/x → 不显示 AI 文案（ai 段不在开头，不误判）                        PASS
15  断网时 /poems/ai/list → 不显示 AI 文案（ai 段不在开头，不误判）                    PASS
16  断网时 /explain + aiRequest 标记 → 提示「AI 助手暂不可用」（标记不依赖路径）            PASS
17  断网时 /explain 无标记 → 不显示 AI 文案（无标记不吃猜）                            PASS
18  401 → 提示「登录已过期，请重新登录」并清登录态、跳登录页                                 PASS
19  403 → 提示「无权限访问」，不动登录态                                           PASS
20  500 + code 50001 → 不显示 AI 文案（既有 else 分支未受影响）                    PASS
21  AI 正常响应 → 解包出 data，且不弹任何提示                                      PASS
22  aiChat 实际发出的 config 带 aiRequest:true（post /ai/chat）             PASS
23  aiSearch 实际发出的 config 带 aiRequest:true（post /ai/search）         PASS
24  aiExplain 实际发出的 config 带 aiRequest:true（post /ai/explain）       PASS
25  fetchAiStatus 实际发出的 config 带 aiRequest:true（get /ai/status）     PASS
26  aiChat / aiExplain 的 25s 超时仍随标记一起传出                             PASS
27  aiSearch / fetchAiStatus 不传 timeout（仍走默认 10s）                   PASS
----------------------------------------------------------------------------------
27/27 PASS, 0 FAIL

ReviewPlay.vue AI 讲解按钮在 503+50301 下的提示文案：AI 助手暂不可用
```

用例 14–17 与 22–27 是 F7 返工新增的：14/15 证明收紧正则后中间段落不再误判，
16 证明标记不依赖路径（后端若保持 `/api/v1/explain` 也不静默失效），
17 证明无标记时不乱猜，22–27 证明 `ai.js` 四个方法**真的**带上了标记、
且标记没把 25s 超时覆盖掉。

### 2.2 这套证据不是空跑：换回改动前的代码会失败

把 `request.js` 换回改动前（`5cd8a98`）的版本再跑同一脚本（初版 17 条用例的版本）：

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

### 3.1 初版与修正后的对照（错误结论保留）

初版这一节的原话是：

> **§三 第 4 行（初版原文，保留作前后对比）**
> 「使用自写对象 `{status: 200, data: {code: 50301}}` 构造响应，验证命中
> `AI_UNAVAILABLE` 分支 —— ✅ 通过。」

**这个 ✅ 是错的**：自写对象绕开了 axios 的拦截器链路，测的是一个复刻品。
真实链路下 HTTP 2xx 会被**成功**拦截器先接住，错误拦截器根本执行不到，
所以初版当时那条分支等于不存在。

修正后（真实 axios 链路实测，见 §二 2.1 第 4、5 项）：

| | 初版结论 | 修正后结论 |
| --- | --- | --- |
| HTTP 200 + `code:50301` 由谁接住 | 错误拦截器的新分支 | **成功拦截器** |
| 初版对应的代码分支是否被执行 | 以为执行了，实际**没有** | 现在真实存在（§1.2 新增） |
| 用户看到的文案 | 以为正确 | `AI 助手暂不可用`（实测） |

### 3.2 六种输入形态（修正后的完整表）

| # | 输入形态 | 由哪个拦截器接住 | 用户看到的文案 | 是否正确 |
| --- | --- | --- | --- | --- |
| 1 | HTTP 503 + `code:50301`（当前后端形态） | 错误拦截器 | AI 助手暂不可用 | ✅ |
| 2 | HTTP 200 + `code:50301`（网关改状态的形态） | **成功拦截器** | AI 助手暂不可用 | ✅ |
| 3 | HTTP 401 + `code:40101` | 错误拦截器 | 登录已过期，请重新登录 + 清登录态跳转 | ✅ |
| 4 | HTTP 403 + `code:40301` | 错误拦截器 | 无权限访问 | ✅ |
| 5 | 无响应（断网 / 连接被拒）+ AI 请求 | 错误拦截器 | AI 助手暂不可用 | ✅ |
| 6 | 无响应 + 非 AI 请求 | 错误拦截器 | 网络错误（axios 原文） | ✅ |

**第 2 行是本版相对初版的关键更正**：初版声称该形态走错误拦截器的新分支，
这是错的。本版在成功拦截器里补了对应的业务码分支，该形态才真正得到「AI 助手暂不可用」。

第 6 行是断网方案的边界：非 AI 接口断网仍是「网络错误」，没有被误伤。

---

## 四、构建与回归

### 4.1 前端构建 —— `npm run build` 在本会话沙箱内**未能执行**

**如实说明：本会话的沙箱禁止 `stdio: 'pipe'` 的子进程，`npm run build` 跑不起来。**
本票返工（v1.5 code review F4）已删除一次性绕行脚手架
`frontend/scripts/build-probe.mjs`，**因此本版对构建这一项没有任何替代证据**，
只剩原样报错。这是诚实但更弱的证据，明确写在这里。

```
$ npm run build
> poetry-platform-frontend@0.1.0 build
> vite build

failed to load config from D:\...\frontend\vite.config.js
error during build:
Error: spawn EPERM
    at ChildProcess.spawn (node:internal/child_process:421:11)
    at Object.spawn (node:child_process:796:9)
    at ensureServiceIsRunning (...\node_modules\esbuild\lib\main.js:1975:29)
    at build (...\node_modules\esbuild\lib\main.js:1873:26)
    at bundleConfigFile (...\node_modules\vite\dist\node\chunks\dep-BK3b2jBa.js:66845:20)
    at loadConfigFromFile (...\node_modules\vite\dist\node\chunks\dep-BK3b2jBa.js:66815:19)
[exit code: 1]
```

已核实这是沙箱边界而非代码问题：

```
$ node -e "const cp=require('child_process'); cp.spawnSync(process.execPath,['-e','0'],{encoding:'utf8'})"
status null err EPERM out undefined
```

`stdio:'pipe'` 被拒；`stdio:'ignore'` / `'inherit'` 正常。esbuild 的服务进程
（`stdio: ["pipe","pipe","inherit"]`）正好需要被拒的那一种。

#### 补测：升权环境下 `npm run build` 通过（原始输出）

返工过程中，实现者受限于 `workspace-write` 权限无法升权，上面那段 EPERM 是其真实遭遇。
随后由**具备升权能力的一方**（副组长本人，非子代理）在同一分支、同一工作区补跑，
拿到完整原始输出：

```
$ npm run build
> poetry-platform-frontend@0.1.0 build
> vite build

vite v5.4.21 building for production...
transforming...
✓ 1791 modules transformed.
rendering chunks...
computing gzip size...

dist/assets/PoetTimeline-*.js        3.91 kB │ gzip:   1.77 kB
dist/assets/ReviewPlan-*.js          4.07 kB │ gzip:   1.91 kB
dist/assets/ReviewPlay-*.js          6.30 kB │ gzip:   2.97 kB
dist/assets/ChallengePlay-*.js       8.46 kB │ gzip:   3.51 kB
dist/assets/PoemList-*.js           23.31 kB │ gzip:   9.30 kB
dist/assets/index-*.js           1,288.17 kB │ gzip: 418.12 kB
✓ built in 5.71s
=== EXIT=0 ===
```

（唯一告警是既有的「chunk 超过 500 kB」，与本次改动无关。）

**结论修正：`npm run build` 在本分支 ✅ 通过，有原始输出。**
前面那段 EPERM 记录保留作为对照，说明的是**权限边界**，不是代码缺陷。

> 保留原错误记录的依据：`DEVELOPMENT.md:146`「失败用例不要删除，修复后保留前后对比」。

（本版改动只动了 `request.js` / `ai.js` 的常量与函数体、`package.json` 的
scripts 字段、文档与脚本目录，未引入新的 import；但这是**推断，不是证据**，
不代替构建。）

> 历史说明（前后对比，保留）：v1.5 T2.1 初版曾用 `frontend/scripts/build-probe.mjs`
> 走 rollup 在进程内完成同一条 SFC 编译链，当时输出为
> `ROLLUP BUILD OK — 12 chunk(s), 1580 module(s), 3521.6 kB` 且
> `src/api/request.js 已编译进依赖图：YES`。该脚本已在 F4 中删除（一次性脚手架、
> 依赖未声明的 `rollup` 传递依赖），所以**这条证据本版无法复现**，仅作为历史留存。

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

按 `DEVELOPMENT.md:144`「必须附带原始测试证据、禁止口头说已测试通过」，本表对
**有原始输出的项才标 ✅**；只有推断没有实测的，一律标 ⚠️ 未验证。

| # | 票面验收项 | 结果 | 说明（证据 / 缺证据的原因） |
| --- | --- | --- | --- |
| 1 | Key 缺失时提示「AI 助手暂不可用」 | ⚠️ **阻塞** | 分支逻辑有真实链路证据（§二 第 1 项），但端到端演示被**上游路由缺 `ai/` 前缀**阻断（§七 ①），请求到不了 50301 |
| 2 | 不跳登录页、令牌未清除 | ✅ | §二 第 2、5、7 项：真实链路下 `logout` 调用次数与 `router.push` 次数均为 0（原始输出见 §2.1） |
| 3 | 之后继续用其它功能正常 | ⚠️ **未验证（部分）** | 有两类实测证据：① 后端 186 用例全绿（§4.2 原始输出）；② §二 第 10–15 项证明非 AI 请求的文案分支未被改动。**但「之后继续用其它功能」是浏览器里的多步操作，本会话没跑过真实页面**，所以整体不标 ✅ |
| 4 | 断网时显示「AI 助手暂不可用」、不白屏 | ✅ | §二 第 6–8 项：真实 ECONNREFUSED 与真实超时两种断网形态均显示该文案，且仍 reject 不白屏（原始输出见 §2.1） |
| 5 | 401 行为未破坏 | ✅ | §二 第 18 项：清登录态 + 跳登录页均照旧（原始输出见 §2.1） |
| 6 | 403 行为未破坏 | ✅ | §二 第 19 项（原始输出见 §2.1） |
| 7 | 未登录访问仍按既有逻辑 | ⚠️ **未验证（推断）** | **本项无实测证据。** 判断依据只是「该路径未改动」这一推断：本分支 diff 不含路由守卫文件、不含 `auth` 相关文件（`git diff develop...HEAD --name-only` 可查）。按 `DEVELOPMENT.md:144`，推断不算证据，故不标 ✅ |
| 8 | 改动前后同一按钮文案对比 | ✅（非截图） | §六 有前后两条**真实链路原始输出**做对比；但不是浏览器截图，截图需路由修复后才能拍（§七 ①） |

**关于第 1 项**：不能标 ✅。代码层面正确，但「清空 Key 点按钮看到人话」这个
用户视角的端到端效果现在演示不出来，原因是上游路由缺前缀，不是本分支的问题。
路由修复后应补一次浏览器实测。

**关于第 3、7 项的返工更正（F6，保留前后对比）**：上一版本这两项都标了 ✅，
理由写的是「该路径未改动」—— 这是**推断，不是证据**，违反 `DEVELOPMENT.md:144`。
本版按「诚实优先」降级为 ⚠️ 未验证，并写明缺的是什么证据。
若组长认为后端 186 全绿 + 分支范围核查足以覆盖第 3 项，可人工改回 ✅，
但报告里必须保留这段说明。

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

## 八、判断题（F8 / F9）的处理与理由

### 8.1 F8：成功拦截器里的 50301 分支 —— **保留**

code review 的 Spec 轴认为 `request.js:67-70`（成功拦截器那条）是
Speculative Generality：父规格 §4.3 明确 50301 配 HTTP 503，票面只要求错误拦截器加分支。

**我的判断：保留。理由三条，按证据强度排序：**

1. **它不是「未发生的臆想」，而是初版返工时被实测命中的真实形态。**
   初版之所以被判错（见 §3.1 前后对比），恰恰是因为当时以为这条分支会执行 、
   实际没有。现在 `verify-ai-degraded.mjs` 用例 4、5 用**真实 HTTP 200 +
   `code:50301`** 跑通了这条分支（原始输出见 §2.1），断言咬住的是 shipped 代码。
   删掉它，用例 4、5 立刻 FAIL —— 也就是说这条分支现在是有回归保护的既有行为，
   不是猜测。
2. **删掉就没有兜底。** 一旦真遇到「网关改写状态码、业务码不变」的形态，
   响应会掉进 `body.code !== 0` 的通用分支，弹出后端 `message`
   （当前后端就写的是「AI 助手暂不可用」，但那是**巧合**、由后端文案决定，
   不是前端保证的）。SPEC #51 要求「识别依据用**业务码**，而不是只看 HTTP 状态」，
   按 HTTP 状态分流等于把这条要求架空。
3. **成本是 4 行，且不引入额外耦合**：它和错误拦截器共用同一个
   `CODE_AI_UNAVAILABLE` 常量与 `MSG_AI_UNAVAILABLE` 文案，
   改口径时只改一处，不存在两份文案漂移的风险。

**我也承认 Spec 轴说得对的地方**：票面确实只要求错误拦截器加分支，
所以这 4 行是**超出票面**的。它超出的方式是「多一层防御」，不是「多加业务」。
组长若坚持删，删掉后必须把用例 4、5 改写为「期望弹出后端 message 而非保证文案」，
不能直接删用例了事。

### 8.2 F9：Divergent Change —— **不同意修**

code review 认为 `request.js` 作为全局拦截器被塞入 AI 的业务码、路径判定、文案，
AI 模块每变一次都要改这里。

**我不同意，理由：**

1. **拦截器本来就该集中处理错误。** `Divergent Change` 指「一个模块因**无关原因**
   被反复改动」。这里 AI 降级的三个东西（业务码、降级标记、文案）都是
   **同一件事**——「AI 请求失败时给用户看什么」——它们只能在一个地方定义，
   否则就会出现「这个页面弹 A、那个页面弹 B」。
   把 AI 错误文案拆出 `request.js`，等于让每个页面自己记得弹，
   与 §1.1「封装层默认带上、页面不必再各自记得写」的既定方向相反。
2. **实际改动面很小。** 从 develop 到本分支，`request.js` 只多了
   一个业务码常量、一句文案常量、一个判定函数和 2 个分支；F7 之后判定函数
   的主路径已经是 `config.aiRequest === true` 一行判断，不再随后端路径漂移。
3. **代价对比**：拆出去要引入新的错误分发层（或让 `ai.js` 自己 catch 再弹），
   会让 `ai.js` 的调用方多一层心智负担，且拦截器仍需保留对 401/403 的处理——
   等于把「AI 的」和「通用的」错误处理分到两个地方，反而更难追踪。

**唯一我会让步的点**：如果将来 AI 降级要加第三种形态（比如「额度用尽」需要
不同 UI，不只是 ElMessage），那就该把 AI 错误的**展现方式**上移到调用方，
拦截器只负责抛结构化错误。现在只有「一句提示 + 不踢登录」这个需求，不值得提前抽象。


---

## 九、诚实结论

**代码改动正确且已验证**：真实 axios 链路下 **27 条断言全绿**（原始输出见 §2.1，
其中 14–17、22–27 是 F7 返工新增）；换回旧代码后本次新增的行为会失败，证明断言有效；
后端 186 用例全绿（`Ran 186 tests` / `OK` / `exit 0`）。

**四项限制如实记录，均不标 ✅**：

1. `npm run build` **在本会话沙箱内跑不了**（`spawn EPERM`，esbuild 需要
   `stdio:'pipe'`）。F4 已删除 rollup 探针，**本版没有任何替代构建证据**，
   合并前必须由无沙箱环境补跑并把原始输出贴进 §4.1。
2. 验收项 1 的**浏览器端到端演示**被上游路由缺前缀阻断，只能标注「阻塞于路由修复」。
   验收项 8 的文案对比已用真实链路给出，但不是截图。
3. 验收项 3、7 由 ✅ **降级为 ⚠️ 未验证**（F6）：原先的理由「该路径未改动」
   是推断不是原始证据。
4. 本报告不含任何浏览器截图 —— 沙箱内既起不了 `npm run dev`，也无法驱动浏览器。

**本票可以合并的前提**（改动正确、无副作用、未触碰任何后端文件），
但上面四项必须在路由修复 / 无沙箱环境 / 真实浏览器里补齐。
**「可以合并」不等于「全部验收通过」** —— 这一点在 F6 返工后尤其要说清楚。
