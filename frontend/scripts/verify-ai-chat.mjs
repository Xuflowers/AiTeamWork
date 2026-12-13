/**
 * AI 对话页（T2.2）静态校验：纯函数单测 + 组件 SSR 渲染
 *
 * 为什么不走浏览器：这个项目没有前端测试框架，也没装 jsdom。本脚本只用
 * `vue` 自带的 `@vue/compiler-sfc` 把 SFC 编译成可被 Node import 的模块，
 * 再用 `@vue/server-renderer` 渲染成 HTML 字符串，然后对字符串断言。
 *
 * 它能咬住的：XSS（`v-html` 路径）、无障碍关联（label/textarea）、
 * 条件分支「不该出现的元素没出现」（限流错误不给重试按钮等）。
 * 它咬不住的：点击、输入、localStorage、刷新重建 —— 那些要真实 DOM，
 * 见 docs/test-reports/ai-chat-2026-12-13.md §二。
 *
 * 运行：npm run verify:ai-chat   （在 frontend 目录下）
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { parse, compileScript } from '@vue/compiler-sfc'
import { createSSRApp, h } from 'vue'
import { renderToString } from '@vue/server-renderer'
import ElementPlus from 'element-plus'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const FE = path.resolve(HERE, '..')
const AI = path.join(FE, 'src/views/ai')
const TMP = path.join(FE, '.verify-ai-chat')

let failures = 0
function expect(name, cond, extra = '') {
  if (cond) { console.log('  PASS', name) } else { failures += 1; console.log('  FAIL', name, extra) }
}
const fileUrl = (p) => pathToFileURL(p).href
fs.rmSync(TMP, { recursive: true, force: true })
fs.mkdirSync(TMP, { recursive: true })

// ---------- 1. 纯函数单测 ----------
console.log('\n[1] ai-session.js 纯函数')
const S = await import(fileUrl(AI + '/ai-session.js'))

const t0 = new Date('2026-12-12T10:00:00+08:00').getTime()
expect('createSession 初始无消息', S.createSession(t0).messages.length === 0)
expect('titleFromText 压平换行并截断', S.titleFromText('第一行\n第二行 很长', 6) === '第一行 第二…', S.titleFromText('第一行\n第二行 很长', 6))
expect('titleFromText 空输入回默认', S.titleFromText('   ') === S.DEFAULT_TITLE)
expect('previewOf 取最后一条并压平', S.previewOf({ messages: [{ role: 'user', content: '静夜思  讲了什么' }] }) === '静夜思 讲了什么')
const hist = S.buildHistory([
  { role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }, { role: 'user', content: '' }, { role: 'x', content: 'c' },
])
expect('buildHistory 只留 role/content 且去空', JSON.stringify(hist) === JSON.stringify([{ role: 'user', content: 'a' }, { role: 'assistant', content: 'b' }]), JSON.stringify(hist))
const many = Array.from({ length: 30 }, (_, i) => ({ role: 'user', content: 'm' + i }))
expect('buildHistory 只带最后 20 条', S.buildHistory(many).length === 20 && S.buildHistory(many)[19].content === 'm29')
expect('normalizeSessions 丢弃坏数据', S.normalizeSessions([null, { id: '' }, 5, { id: 'ok', messages: [] }]).length === 1)
expect('normalizeSessions 丢弃无内容消息', S.normalizeSessions([{ id: 'a', messages: [{ role: 'user', content: '' }, { role: 'user', content: 'hi' }] }])[0].messages.length === 1)
expect('sortSessions 按 updatedAt 倒序', S.sortSessions([{ id: 'a', updatedAt: 1 }, { id: 'b', updatedAt: 3 }])[0].id === 'b')
// 刷新后应该落到「最近真正聊过的一段」：存储按 updatedAt 倒序，[0] 可能是空会话
const twoSessions = [{ id: 'empty', updatedAt: 9, messages: [] }, { id: 'spoken', updatedAt: 8, messages: [{ role: 'user', content: 'hi' }] }]
expect('pickStartupSessionId 跳过空会话', S.pickStartupSessionId(twoSessions) === 'spoken', S.pickStartupSessionId(twoSessions))
expect('pickStartupSessionId 全空时退回第一段', S.pickStartupSessionId([{ id: 'a', messages: [] }, { id: 'b', messages: [] }]) === 'a')
expect('pickStartupSessionId 无会话时给空串', S.pickStartupSessionId([]) === '' && S.pickStartupSessionId(null) === '')
expect('MAX_MESSAGE_LEN 与后端一致', S.MAX_MESSAGE_LEN === 2000)
expect('DEFAULT_TITLE 已导出', S.DEFAULT_TITLE === '新的对话')
const groups = S.groupSessionsByDay([{ id: 'a', updatedAt: Date.now() }, { id: 'b', updatedAt: Date.now() - 25 * 3600 * 1000 }], Date.now())
expect('groupSessionsByDay 今天/昨天分组', groups[0].label === '今天' && groups[1].label === '昨天', JSON.stringify(groups.map((g) => g.label)))
expect('50301 翻译成不可用', S.describeChatError({ code: 50301 }).includes('AI 助手暂不可用'))
expect('429 翻译成限流', S.describeChatError({ code: 429 }).includes('太频繁'))
expect('无 response 翻译成后端未启动', S.describeChatError({ message: 'Network Error' }).includes('8000'))

// ---------- 2. 编译 SFC 到可被 node import 的模块 ----------
fs.writeFileSync(path.join(TMP, 'stub-ai.mjs'), "export const aiChat = async () => ({ reply: 'x', model: 'y' })\nexport const fetchAiStatus = async () => ({ available: true })\nexport const aiSearch = async () => ({})\nexport const aiExplain = async () => ({})\n", 'utf8')

const SESSION_URL = fileUrl(AI + '/ai-session.js')

function compileTo(name, srcFile, rewrites) {
  const src = fs.readFileSync(path.join(AI, srcFile), 'utf8')
  const { descriptor, errors } = parse(src, { filename: srcFile })
  if (errors.length) throw new Error(srcFile + ': ' + errors[0].message)
  const compiled = compileScript(descriptor, { id: 'chk_' + name, inlineTemplate: true })
  let code = compiled.content
  for (const [from, to] of rewrites) code = code.split(from).join(to)
  const out = path.join(TMP, name + '.mjs')
  fs.writeFileSync(out, code, 'utf8')
  return out
}

const REWRITE_COMPONENTS = [["'../ai-session'", "'" + SESSION_URL + "'"]]
compileTo('ChatSessionList', 'components/ChatSessionList.vue', REWRITE_COMPONENTS)
compileTo('ChatMessage', 'components/ChatMessage.vue', REWRITE_COMPONENTS)
compileTo('ChatComposer', 'components/ChatComposer.vue', REWRITE_COMPONENTS)
const AICHAT_MOD = compileTo('AIChat', 'AIChat.vue', [
  ["'@/api/ai'", "'./stub-ai.mjs'"],
  ["'./components/ChatSessionList.vue'", "'./ChatSessionList.mjs'"],
  ["'./components/ChatMessage.vue'", "'./ChatMessage.mjs'"],
  ["'./components/ChatComposer.vue'", "'./ChatComposer.mjs'"],
  ["'./ai-session'", "'" + SESSION_URL + "'"],
])

async function render(modPath, props) {
  const mod = await import(fileUrl(modPath) + '?t=' + Date.now())
  const app = createSSRApp({ render: () => h(mod.default, props) })
  app.use(ElementPlus)
  return renderToString(app)
}

// ---------- 3. SSR 渲染各组件 ----------
console.log('\n[2] 组件 SSR 渲染')
{
  const html = await render(path.join(TMP, 'ChatSessionList.mjs'), {
    sessions: [
      { id: 's1', title: '静夜思讲了什么', messages: [{ role: 'user', content: '静夜思讲了什么' }], updatedAt: Date.now() },
      { id: 's2', title: '王之涣登鹳雀楼', messages: [{ role: 'assistant', content: '白日依山尽' }], updatedAt: Date.now() - 3 * 3600 * 1000 },
    ],
    activeId: 's1',
  })
  console.log('  -- ChatSessionList', html.length, 'chars')
  expect('渲染会话标题', html.includes('静夜思讲了什么'))
  expect('渲染摘要', html.includes('白日依山尽'))
  expect('当前会话 aria-current 只出现一次', (html.match(/aria-current/g) || []).length === 1, String((html.match(/aria-current/g) || []).length))
  expect('删除按钮有可读标签', html.includes('删除对话'))
  expect('按天分组标签', html.includes('今天'))
}
{
  const html = await render(path.join(TMP, 'ChatSessionList.mjs'), { sessions: [], activeId: '' })
  expect('空态提示', html.includes('还没有对话'))
  expect('空态无删除按钮', !html.includes('session-del'))
}
{
  const html = await render(path.join(TMP, 'ChatMessage.mjs'), {
    message: { id: 'm1', role: 'assistant', content: '第一行\n<img src=x onerror=alert(1)>', model: 'ernie-4' }, retryable: false,
  })
  console.log('  -- ChatMessage', html.length, 'chars')
  expect('换行不再用 <br>', !html.includes('<br>'))
  expect('尖括号被转义（无注入）', html.includes('&lt;img'), html.slice(0, 300))
  expect('显示模型名', html.includes('ernie-4'))
}
{
  const html = await render(path.join(TMP, 'ChatMessage.mjs'), {
    message: { id: 'm2', role: 'assistant', content: '', error: '连不上后端服务，请确认后端已启动（默认 8000 端口）后重试。' }, retryable: true,
  })
  expect('错误态显示原因', html.includes('连不上后端服务'))
  expect('可重试时给按钮', html.includes('重新提问'))
}
{
  const html = await render(path.join(TMP, 'ChatMessage.mjs'), {
    message: { id: 'm3', role: 'assistant', content: '', error: '提问太频繁了：每分钟最多 20 次，歇一会儿再问。' }, retryable: true,
  })
  expect('限流错误不给重试按钮', !html.includes('重新提问'))
}
{
  const html = await render(path.join(TMP, 'ChatComposer.mjs'), { modelValue: '你好', loading: false, disabled: false })
  console.log('  -- ChatComposer', html.length, 'chars')
  expect('字数计数器', html.includes('2 / 2000'))
  expect('Enter 提示', html.includes('Enter 发送'))
  expect('label 与 textarea 关联', html.includes('for="ai-chat-input"') && html.includes('id="ai-chat-input"'))
  expect('发送按钮渲染', html.includes('send-btn') || html.includes('发送'))
}

// ---------- 4. 编排层 ----------
console.log('\n[3] AIChat.vue 编排层 SSR')
{
  const html = await render(AICHAT_MOD)
  console.log('  -- AIChat', html.length, 'chars')
  expect('左右两栏都在', html.includes('session-list') && html.includes('chat-main'))
  expect('标题存在', html.includes('AI 诗词助手'))
  expect('空态引导', html.includes('问问古诗词'))
  expect('输入区渲染', html.includes('ai-chat-input'))
  expect('已无 v-html 的 content div', !html.includes('class="content"'))
}

fs.rmSync(TMP, { recursive: true, force: true })
console.log('\n==== ' + (failures === 0 ? 'ALL PASS' : failures + ' FAILURES') + ' ====')
process.exit(failures ? 1 : 0)

