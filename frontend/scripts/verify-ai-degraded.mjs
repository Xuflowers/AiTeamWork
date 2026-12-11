/**
 * 真实链路验证：AI 降级提示（issue #52）
 *
 * 目的：用**真实的 axios 实例**跑 `src/api/request.js` 里 shipped 的拦截器，
 * 而不是手写一个复刻的 axios 错误对象。上一版报告的 §三 第 4 行就是因为用了
 * 自写对象，才把「HTTP 200 + 业务码 50301」误判成走错误拦截器。
 *
 * 做法：
 * 1. 直接 `import` 真实的 `src/api/request.js`，被验证的拦截器逻辑一行不改。
 *    只把它依赖的三样「非被验证逻辑」在模块解析层换成桩：
 *    `element-plus` 的 ElMessage（收集弹出的文案）、`@/router`（记录跳转）、
 *    `@/stores/user`（记录是否清登录态）。用的是 Node 自带的
 *    `module.registerHooks`，不打包、不复制源码。
 * 2. 起一个真实的本机 HTTP 服务，让 axios 走真实 TCP 往返，得到真实的
 *    `err.response` / `err.config`；「断网」用真实 ECONNREFUSED 与真实超时构造。
 * 3. 断言用户看到的文案，以及登录态是否被动过。
 * 4. （v1.5 code review F7 起）额外把 `@/api/request` 换成捕获桩，抓 `src/api/ai.js`
 *    四个方法实际构造出的 config，确认它们都带 `aiRequest: true` 降级标记。
 *    被验证的 `ai.js` 同样一行不改。
 *
 * 运行：node scripts/verify-ai-degraded.mjs   （在 frontend 目录下）
 */
import { registerHooks } from 'node:module'
import http from 'node:http'

// ---------------------------------------------------------------- 桩（仅三样）
const STUB_ELEMENT_PLUS = `
export const ElMessage = {
  error: (msg) => { globalThis.__probe.messages.push(String(msg)) },
}
`
const STUB_ROUTER = `
export default {
  push: (loc) => { globalThis.__probe.pushes.push(loc) },
  currentRoute: { value: { fullPath: '/review/play' } },
}
`
const STUB_USER_STORE = `
export function useUserStore() { return globalThis.__probe.store }
`
// F7 专用：只在「捕获 ai.js 构造出的 config」这一步替换 @/api/request，
// 其余用例里 request.js 走真实相对路径导入，不受影响。
const STUB_API_REQUEST = `
const capture = (method) => (url, body, config) => {
  globalThis.__probe.calls.push({ method, url, body, config })
  return Promise.resolve({ ok: true })
}
export default { post: (u, b, c) => capture('post')(u, b, c), get: (u, c) => capture('get')(u, null, c) }
`

const STUBS = new Map([
  ['element-plus', STUB_ELEMENT_PLUS],
  ['@/router', STUB_ROUTER],
  ['@/stores/user', STUB_USER_STORE],
  ['@/api/request', STUB_API_REQUEST],
])

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (STUBS.has(specifier)) {
      return { url: 'stub:' + specifier, shortCircuit: true }
    }
    return nextResolve(specifier, context)
  },
  load(url, context, nextLoad) {
    if (url.startsWith('stub:')) {
      return { format: 'module', source: STUBS.get(url.slice('stub:'.length)), shortCircuit: true }
    }
    return nextLoad(url, context)
  },
})

// ---------------------------------------------------------------- 真实后端
const ok = (data) => ({ code: 0, message: 'ok', data })
const err = (code, message) => ({ code, message, data: null })

function startServer() {
  const server = http.createServer((req, res) => {
    const url = (req.url || '').split('?')[0]
    const send = (status, body) => {
      res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' })
      res.end(JSON.stringify(body))
    }
    // AI 不可用：后端当前形态（HTTP 503 + 业务码 50301）
    if (url === '/api/v1/explain') return send(503, err(50301, 'AI 助手暂不可用'))
    // 网关把状态改成 2xx 但业务码不变的形态（上一版报告 §三 第 4 行想验证的就是这个）
    if (url === '/api/v1/status') return send(200, err(50301, 'AI 助手暂不可用'))
    // 正常 AI 响应
    if (url === '/api/v1/chat') return send(200, ok({ reply: '床前明月光', cached: false }))
    // 既有 401 / 403 / 500 分支
    if (url === '/api/v1/auth/login') return send(401, err(40101, '令牌已过期'))
    if (url === '/api/v1/admin/users') return send(403, err(40301, '无权限'))
    if (url === '/api/v1/poems') return send(500, err(50001, '服务器异常，请稍后重试'))
    // 永不响应，用于构造真实的前端超时
    if (url === '/api/v1/hang') return
    send(404, err(40401, '未找到'))
  })
  return new Promise((resolve) => {
    server.listen(0, '127.0.0.1', () => resolve({ server, port: server.address().port }))
  })
}

// ---------------------------------------------------------------- 断言
const results = []
const check = (name, pass, detail) => results.push({ name, pass, detail })

async function main() {
  const probe = {
    messages: [],
    pushes: [],
    logoutCalls: 0,
    calls: [],
    store: { token: 'fake-token', user: { role: 'USER' }, logout() { probe.logoutCalls += 1 } },
  }
  globalThis.__probe = probe

  const { default: service } = await import('../src/api/request.js')
  const { server, port } = await startServer()
  const liveOrigin = `http://127.0.0.1:${port}/api/v1`
  // 一个必然连不上的端口：构造真实的「没有 HTTP 响应」（断网 / 连接被拒）
  const deadOrigin = 'http://127.0.0.1:9/api/v1'

  async function run(baseURL, call) {
    probe.messages.length = 0
    probe.pushes.length = 0
    probe.logoutCalls = 0
    service.defaults.baseURL = baseURL
    let rejected = false
    let payload
    try {
      payload = await call()
    } catch (e) {
      rejected = true
      payload = e
    }
    return {
      messages: [...probe.messages],
      logoutCalls: probe.logoutCalls,
      pushes: probe.pushes.length,
      rejected,
      payload,
    }
  }

  // 1. AI 不可用的当前后端形态：HTTP 503 + 业务码 50301
  //    这条用的就是 ReviewPlay.vue 里 AI 讲解按钮发出的**同一个请求**
  //    （`request.post('/ai/explain', { poem_id, question_type: 'fill' })`），
  //    所以它弹出的文案就是那个按钮的文案 —— 记下来供「改动前后对比」用。
  let reviewPlayMessage = null
  {
    const r = await run(liveOrigin, () => service.post('/explain', { poem_id: 1, question_type: 'fill' }))
    reviewPlayMessage = r.messages[0] ?? '(未弹出任何提示)'
    check('HTTP 503 + code 50301 → 提示「AI 助手暂不可用」',
      r.messages.length === 1 && r.messages[0] === 'AI 助手暂不可用', r)
    check('HTTP 503 + code 50301 → 未清登录态、未跳登录页',
      r.logoutCalls === 0 && r.pushes === 0, { logoutCalls: r.logoutCalls, pushes: r.pushes })
    check('HTTP 503 + code 50301 → 仍然 reject（调用方可恢复按钮）', r.rejected === true, { rejected: r.rejected })
  }

  // 2. 关键：HTTP 200 + 业务码 50301 —— 由**成功**拦截器接住（上一版报告在此判错）
  {
    const r = await run(liveOrigin, () => service.get('/status'))
    check('HTTP 200 + code 50301 → 提示「AI 助手暂不可用」（成功拦截器分支）',
      r.messages.length === 1 && r.messages[0] === 'AI 助手暂不可用', r)
    check('HTTP 200 + code 50301 → 未清登录态、未跳登录页',
      r.logoutCalls === 0 && r.pushes === 0, { logoutCalls: r.logoutCalls, pushes: r.pushes })
  }

  // 3. 断网等价场景一：连接被拒（真实 ECONNREFUSED，没有 HTTP 响应）
  {
    const r = await run(deadOrigin, () => service.post('/explain', { poem_id: 1, question_type: 'fill' }))
    check('断网（连接被拒）点 AI 按钮 → 提示「AI 助手暂不可用」',
      r.messages.length === 1 && r.messages[0] === 'AI 助手暂不可用', r)
    check('断网点 AI 按钮 → 未清登录态、未跳登录页',
      r.logoutCalls === 0 && r.pushes === 0, { logoutCalls: r.logoutCalls, pushes: r.pushes })
    check('断网点 AI 按钮 → 仍然 reject，页面不会白屏', r.rejected === true, { rejected: r.rejected })
  }

  // 4. 断网等价场景二：真实前端超时（服务器不响应）
  //    用 /hang 而非四条实际路径：刻意验证「超时 + aiRequest 标记」的组合，
  //    即路径不在兜底列表内时，标记仍能让它被认作 AI 请求。
  {
    const r = await run(liveOrigin, () => service.post('/hang', {}, { timeout: 300, aiRequest: true }))
    check('AI 请求前端超时（带 aiRequest 标记）→ 提示「AI 助手暂不可用」',
      r.messages.length === 1 && r.messages[0] === 'AI 助手暂不可用', r)
  }
  // 4b. 超时但无标记且不在兜底路径内 → 走通用网络错误，不误伤
  {
    const r = await run(liveOrigin, () => service.post('/hang', {}, { timeout: 300 }))
    check('前端超时 + 无标记 + 不在兜底路径 → 不显示 AI 文案（未误伤）',
      r.messages.length === 1 && r.messages[0] !== 'AI 助手暂不可用', r)
  }

  // 5. 不误伤：非 AI 接口断网，仍是通用网络错误文案
  {
    const r = await run(deadOrigin, () => service.get('/poems'))
    check('非 AI 接口断网 → 不显示 AI 文案（未误伤）',
      r.messages.length === 1 && r.messages[0] !== 'AI 助手暂不可用', r)
  }

  // 5b. 路径判定的边界：这些都不该被当成 AI 请求。
  //     注：以下是**无 aiRequest 标记**时的兜底路径判定；ai.js 的四个方法现在带标记，
  //     不参与这套判定。
  for (const url of ['/paint/1', '/poems?q=ai/explain', '/mail/2']) {
    const r = await run(deadOrigin, () => service.get(url))
    check(`断网时 ${url}（无标记）→ 不显示 AI 文案（路径兜底不误伤）`,
      r.messages.length === 1 && r.messages[0] !== 'AI 助手暂不可用', r)
  }

  // 5c. issue #58 裁定后的边界：AI 实际路径为 /{chat,search,explain,status}，不含 ai/ 段。
  //     兜底改为精确匹配这四条，以下路径均不在列表内，必须不误判。
  for (const url of ['/mail/ai/x', '/poems/ai/list', '/ai/explain', '/ai/chat']) {
    const r = await run(deadOrigin, () => service.get(url))
    check(`断网时 ${url} → 不显示 AI 文案（不在四条实际路径内，不误判）`,
      r.messages.length === 1 && r.messages[0] !== 'AI 助手暂不可用', r)
  }

  // 5d. F7 核心：标记优先，且与路径完全无关。
  //     任意路径（甚至不在四条兜底内）带标记就必须显示 AI 文案 ——
  //     这是后端路由将来再变动时也不会静默失效的保证。
  {
    const r = await run(deadOrigin, () => service.post('/nonexistent-ai-endpoint', {}, { aiRequest: true }))
    check('断网时任意路径 + aiRequest 标记 → 提示「AI 助手暂不可用」（标记不依赖路径）',
      r.messages.length === 1 && r.messages[0] === 'AI 助手暂不可用', r)
  }
  // 5e. /explain 在四条兜底路径内，即使无标记也应显示 AI 文案
  //     （这是 ReviewPlay.vue / ChallengePlay.vue 直接调用时的实际情形）
  {
    const r = await run(deadOrigin, () => service.post('/explain', {}))
    check('断网时 /explain 无标记 → 仍提示「AI 助手暂不可用」（/explain 在兜底路径内）',
      r.messages.length === 1 && r.messages[0] === 'AI 助手暂不可用', r)
  }

  // 6. 既有 401 行为未被破坏
  {
    const r = await run(liveOrigin, () => service.post('/auth/login', {}))
    check('401 → 提示「登录已过期，请重新登录」并清登录态、跳登录页',
      r.messages[0] === '登录已过期，请重新登录' && r.logoutCalls === 1 && r.pushes === 1, r)
  }

  // 7. 既有 403 行为未被破坏
  {
    const r = await run(liveOrigin, () => service.get('/admin/users'))
    check('403 → 提示「无权限访问」，不动登录态',
      r.messages[0] === '无权限访问' && r.logoutCalls === 0 && r.pushes === 0, r)
  }

  // 8. 其它服务端错误：不显示 AI 文案。
  //    注意这里的文案是 axios 原文 `Request failed with status code 500`，
  //    而不是后端的 message —— 这是**改动前就存在**的既有行为（500 落进最后的 else
  //    分支，取 err.message）。本票不改变它，只确保不误报 AI 文案。
  {
    const r = await run(liveOrigin, () => service.get('/poems'))
    check('500 + code 50001 → 不显示 AI 文案（既有 else 分支未受影响）',
      r.messages.length === 1 && r.messages[0] !== 'AI 助手暂不可用', r)
  }

  // 9. 正常 AI 响应不受影响
  {
    const r = await run(liveOrigin, () => service.post('/chat', { message: '你好' }))
    check('AI 正常响应 → 解包出 data，且不弹任何提示',
      r.messages.length === 0 && r.payload?.reply === '床前明月光', r)
  }

  // 10. F7 配套：ai.js 的四个方法必须**真的**带上 aiRequest 标记。
  //     这里把 @/api/request 换成捕获桩，抓 ai.js 实际构造出的 config，
  //     ai.js 自己的代码一行不改。桩只影响这一组用例。
  {
    probe.calls = []
    const ai = await import('../src/api/ai.js')
    ai.aiChat({ message: '你好' })
    ai.aiSearch({ query: '李白写的送别诗' })
    ai.aiExplain({ poem_id: 1, question_type: 'fill' })
    ai.fetchAiStatus()
    const expect = [
      ['aiChat', 'post', '/chat'],
      ['aiSearch', 'post', '/search'],
      ['aiExplain', 'post', '/explain'],
      ['fetchAiStatus', 'get', '/status'],
    ]
    expect.forEach((entry, i) => {
      const [name, method, url] = entry
      const call = probe.calls[i]
      check(`${name} 实际发出的 config 带 aiRequest:true（${method} ${url}）`,
        !!call && call.method === method && call.url === url && call.config?.aiRequest === true,
        { expect: { method, url, aiRequest: true }, actual: call ?? null })
    })
    // 超时没有被标记覆盖掉（aiSearch 走默认值，不传 timeout）
    check('aiChat / aiExplain 的 25s 超时仍随标记一起传出',
      probe.calls[0]?.config?.timeout === 25000 && probe.calls[2]?.config?.timeout === 25000,
      { aiChat: probe.calls[0]?.config, aiExplain: probe.calls[2]?.config })
    check('aiSearch / fetchAiStatus 不传 timeout（仍走默认 10s）',
      probe.calls[1]?.config?.timeout === undefined && probe.calls[3]?.config?.timeout === undefined,
      { aiSearch: probe.calls[1]?.config, fetchAiStatus: probe.calls[3]?.config })
  }

  server.close()

  // ---------------------------------------------------------------- 输出
  const pad = (s, n) => String(s) + ' '.repeat(Math.max(0, n - [...String(s)].length))
  console.log('\n真实 axios 链路验证 —— frontend/src/api/request.js（shipped 拦截器，未改写）\n')
  console.log(pad('#', 4) + pad('用例', 64) + '结果')
  console.log('-'.repeat(82))
  let failed = 0
  results.forEach((r, i) => {
    if (!r.pass) failed += 1
    console.log(pad(i + 1, 4) + pad(r.name, 64) + (r.pass ? 'PASS' : 'FAIL'))
  })
  console.log('-'.repeat(82))
  console.log(`${results.length - failed}/${results.length} PASS, ${failed} FAIL`)

  console.log(`\nReviewPlay.vue AI 讲解按钮在 503+50301 下的提示文案：${reviewPlayMessage}`)

  if (failed) {
    console.log('\n失败明细：')
    for (const r of results.filter((x) => !x.pass)) {
      console.log(`- ${r.name}`)
      console.log('  ' + JSON.stringify(r.detail, null, 2).replace(/\n/g, '\n  '))
    }
  }
  process.exit(failed ? 1 : 0)
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})
