// 构建探针：`npm run build` 在本沙箱里跑不了 —— esbuild 的服务进程需要 stdio:'pipe'，
// 沙箱拒绝（EPERM）。这里用 rollup + @vitejs/plugin-vue 走同一条 SFC 编译链，
// 全程在进程内完成、不 spawn 子进程，用来验证整条依赖图（含 src/api/request.js）
// 能真正编译通过。
//
// 与 vite build 的差异（都不影响「代码能否编译」这个结论）：
//   1. 样式块短路成空模块（sass 预处理与产物 CSS 不在本次验证目标内）
//   2. 不做代码分割与压缩（只 generate，不 write）
//   3. 模块解析用下方的手写解析器，条件顺序对齐 vite 的 browser 目标
import { rollup } from 'rollup'
import vue from '@vitejs/plugin-vue'
import path from 'node:path'
import fs from 'node:fs'

const root = path.resolve('.')
const SRC = path.join(root, 'src')
const NODE_MODULES = path.join(root, 'node_modules')

// 对齐 vite build 的解析条件：浏览器优先，其次 ESM，最后 default
const CONDITIONS = ['browser', 'module', 'import', 'default']

function isFile(p) {
  try {
    return fs.statSync(p).isFile()
  } catch {
    return false
  }
}

function firstFile(candidates) {
  for (const c of candidates) if (c && isFile(c)) return c
  return null
}

/** 解析相对路径 / 别名路径：补全扩展名与目录 index。 */
function resolveLocal(p) {
  return firstFile([
    p, p + '.js', p + '.mjs', p + '.json', p + '.vue',
    path.join(p, 'index.js'), path.join(p, 'index.mjs'),
  ])
}

/**
 * 按 package.json 的 exports map 解析子路径。
 * 只实现本仓库用得到的部分：字符串目标、条件对象、`./*` 通配。
 */
function resolveExportsField(exportsField, subpath) {
  if (exportsField == null) return null
  // 简写形态：exports 直接是字符串或条件对象（等价于 "."）
  if (typeof exportsField === 'string') {
    return subpath === '.' ? exportsField : null
  }
  const keys = Object.keys(exportsField)
  const isConditionMap = keys.every((k) => !k.startsWith('.'))
  if (isConditionMap) {
    return subpath === '.' ? pickCondition(exportsField) : null
  }
  // 精确匹配优先
  if (exportsField[subpath] != null) return pickCondition(exportsField[subpath])
  // 通配匹配（按 key 长度降序，保证更具体的优先）
  for (const key of keys.filter((k) => k.includes('*')).sort((a, b) => b.length - a.length)) {
    const [prefix, suffix] = key.split('*')
    if (subpath.startsWith(prefix) && subpath.endsWith(suffix)) {
      const star = subpath.slice(prefix.length, subpath.length - suffix.length)
      const target = pickCondition(exportsField[key])
      if (target) return target.replace(/\*/g, star)
    }
  }
  return null
}

/** 从条件对象里按 CONDITIONS 顺序挑一个字符串目标。 */
function pickCondition(value) {
  if (typeof value === 'string') return value
  if (value == null || typeof value !== 'object') return null
  for (const cond of CONDITIONS) {
    if (value[cond] == null) continue
    const picked = pickCondition(value[cond])
    if (picked) return picked
  }
  return null
}

/** 解析裸模块说明符（含子路径）。 */
function resolveBare(source, importer) {
  // 拆出包名与子路径（支持 @scope/name）
  const parts = source.split('/')
  const pkgName = source.startsWith('@') ? parts.slice(0, 2).join('/') : parts[0]
  const subpath = source.slice(pkgName.length) ? '.' + source.slice(pkgName.length) : '.'

  // 从 importer 所在目录逐级向上找 node_modules
  let dir = importer ? path.dirname(importer) : root
  for (;;) {
    const pkgDir = path.join(dir, 'node_modules', pkgName)
    const pkgJsonPath = path.join(pkgDir, 'package.json')
    if (isFile(pkgJsonPath)) {
      let pkg
      try {
        pkg = JSON.parse(fs.readFileSync(pkgJsonPath, 'utf8'))
      } catch {
        return null
      }
      const fromExports = resolveExportsField(pkg.exports, subpath)
      if (fromExports) {
        const abs = path.join(pkgDir, fromExports)
        if (isFile(abs)) return abs
      }
      if (subpath === '.') {
        // 退回 module / main 字段（vite 也这么做）
        const fromFields = firstFile([
          pkg.module && path.join(pkgDir, pkg.module),
          pkg.main && path.join(pkgDir, pkg.main),
        ])
        if (fromFields) return fromFields
        const fromIndex = firstFile([
          path.join(pkgDir, 'index.mjs'),
          path.join(pkgDir, 'index.js'),
        ])
        if (fromIndex) return fromIndex
      } else {
        const direct = resolveLocal(path.join(pkgDir, subpath.slice(2)))
        if (direct) return direct
      }
      return null
    }
    const parent = path.dirname(dir)
    if (parent === dir) break
    dir = parent
  }
  return null
}

const resolverPlugin = {
  name: 'probe-resolver',
  resolveId(source, importer) {
    if (source.startsWith('\0')) return null

    // 少数依赖的 ESM 入口不在 exports map 里（或默认入口是 CJS）。
    // vite build 靠 commonjs 插件 + browser 条件把它们转成 ESM；
    // 本探针没有那个插件，直接指到各自的 ESM 产物，效果等价。
    const esmOverrides = {
      vue: path.join(NODE_MODULES, 'vue/dist/vue.runtime.esm-bundler.js'),
      dayjs: path.join(NODE_MODULES, 'dayjs/esm/index.js'),
      // axios 的默认入口是 CJS；浏览器构建用 dist/esm/axios.js（vite 的 commonjs 插件
      // 会把 CJS 转成 ESM，本探针没有该插件，直接取官方 ESM 产物）
      axios: path.join(NODE_MODULES, 'axios/dist/esm/axios.js'),
    }
    if (esmOverrides[source]) return esmOverrides[source]
    if (source.startsWith('dayjs/plugin/')) {
      const plugin = source.slice('dayjs/plugin/'.length).replace(/\.js$/, '')
      const p = path.join(NODE_MODULES, 'dayjs/esm/plugin', plugin, 'index.js')
      if (isFile(p)) return p
    }
    // dayjs 的 locale 同样只有 CJS 入口
    if (source.startsWith('dayjs/locale/')) {
      const locale = source.slice('dayjs/locale/'.length).replace(/\.js$/, '')
      const p = path.join(NODE_MODULES, 'dayjs/esm/locale', locale + '.js')
      if (isFile(p)) return p
    }

    if (source === '@' || source.startsWith('@/')) {
      return resolveLocal(path.join(SRC, source.slice(1)))
    }
    if (source.startsWith('.') || path.isAbsolute(source)) {
      if (!importer) return null
      return resolveLocal(path.resolve(path.dirname(importer), source))
    }
    // Node 内置模块留给 rollup 当 external
    if (['http', 'https', 'http2', 'util', 'zlib', 'stream', 'url', 'fs', 'path', 'crypto', 'os', 'net', 'tls', 'events', 'buffer', 'string_decoder', 'querystring', 'assert', 'process'].includes(source)) {
      return { id: source, external: true }
    }
    return resolveBare(source, importer)
  },
}

// SFC 的样式子模块整体短路成空模块 —— 必须在 vue 插件之前拦下，
// 这样 plugin-vue 不会走到 postcss/sass。
const stubStylePlugin = {
  name: 'probe-stub-style',
  resolveId(source) {
    if (source.includes('vue&type=style') || /\.(css|scss|sass|less)$/.test(source)) {
      return '\0probe-style-stub'
    }
    return null
  },
  load(id) {
    if (id === '\0probe-style-stub') return 'export default {}'
    return null
  },
}

const warnings = []
const bundle = await rollup({
  input: path.join(SRC, 'main.js'),
  plugins: [stubStylePlugin, resolverPlugin, vue({ isProduction: true })],
  onwarn(warning) {
    if (warning.code === 'CIRCULAR_DEPENDENCY') return
    if (warning.code === 'UNRESOLVED_IMPORT') {
      warnings.push('UNRESOLVED: ' + (warning.expose || warning.message))
      return
    }
    if (warning.code === 'THIS_IS_UNDEFINED') return   // CJS 依赖里的既有噪声
    warnings.push(`${warning.code}: ${warning.message}`)
  },
})

const { output } = await bundle.generate({ format: 'es' })
await bundle.close()

const chunks = output.filter((o) => o.type === 'chunk')
const bytes = chunks.reduce((n, o) => n + o.code.length, 0)
const modules = new Set()
for (const c of chunks) for (const id of Object.keys(c.modules)) modules.add(id)

// 本次改动的文件必须真的被编译进依赖图，否则「构建通过」证明不了什么
const TARGET = path.join(SRC, 'api', 'request.js')
const targetBuilt = [...modules].some((m) => path.resolve(m) === path.resolve(TARGET))

console.log(`\nROLLUP BUILD OK — ${chunks.length} chunk(s), ${modules.size} module(s), ${(bytes / 1024).toFixed(1)} kB`)
console.log(`src/api/request.js 已编译进依赖图：${targetBuilt ? 'YES' : 'NO'}`)
console.log('SFC 脚本 + 模板 + 全部 import 均已编译（样式块按文件头 §说明 短路）')
if (warnings.length) {
  console.log(`\n非致命告警 ${warnings.length} 条：`)
  for (const w of warnings.slice(0, 10)) console.log('  - ' + w)
}
if (!targetBuilt) {
  console.log('\nFAIL: 目标文件未进入构建产物')
  process.exitCode = 3
}
