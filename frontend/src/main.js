/**
 * 前端入口：初始化 Vue、Element Plus、Pinia、Router
 */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

import App from './App.vue'
import router from './router'
import './styles/main.scss'

const app = createApp(App)

// 全局注册 Element Plus 图标（方便组员直接用）
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.use(createPinia())
app.use(router)
// 指定中文语言包：分页栏「共 12 条」「条/页」、消息框默认按钮等才会是中文
app.use(ElementPlus, { locale: zhCn })

app.mount('#app')
