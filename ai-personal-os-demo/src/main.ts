import { createApp, watch } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import KnowledgeWorkspace from './views/KnowledgeWorkspace.vue'
import Reminders from './views/Reminders.vue'
import Dashboard from './views/Dashboard.vue'
import Tasks from './views/Tasks.vue'
import Goals from './views/Goals.vue'
import Schedule from './views/Schedule.vue'
import GlassLab from './views/GlassLab.vue'
import Settings from './views/Settings.vue'
import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import './style.css'
import './liquid-glass.css'
import './knowledge.css'
import './visual-reference.css'
import './uiMotion.css'
import './deadlines.css'
import './themes.css'
import { liquidGlass } from './liquidGlass'
import { setWallpaperDiagnostic } from './softglass/wallpaper'
import { homeReminders } from './navigation'
import { store } from './store'
import { preferences } from './preferences'
import { syncNativeReminders } from './nativeReminders'
import { installMotionVariables } from './surfaceMotion'

installMotionVariables(document.documentElement.style)

watch(() => [store.tasks, preferences.systemNotifications], () => {
  syncNativeReminders(store.tasks, preferences.systemNotifications)
}, { deep: true, immediate: true })

setWallpaperDiagnostic(false)

const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior(to, _from, savedPosition) {
    if (to.path === homeReminders.path) {
      if (to.hash === homeReminders.hash) return { el: homeReminders.hash, top: 76 }
      if (savedPosition) return savedPosition
    }
    return { top: 0 }
  },
  routes: [
    { path: '/', component: KnowledgeWorkspace, props: { view: 'home' }, meta: { title: '助手工作台' } },
    { path: '/library', component: KnowledgeWorkspace, props: { view: 'library' }, meta: { title: '知识库' } },
    { path: '/today', component: Dashboard, meta: { title: '任务概览' } },
    { path: '/tasks', component: Tasks, meta: { title: '任务' } },
    { path: '/goals', component: Goals, meta: { title: '目标与规划' } },
    { path: '/planning', redirect: to=>({path:'/goals',query:{...to.query,view:'planning'}}) },
    { path: '/schedule', component: Schedule, meta: { title: '日程' } },
    { path: '/reminders', component: Reminders, meta: { title: '提醒' } },
    { path: '/settings', component: Settings, meta: { title: '设置' } },
    { path: '/glass-lab', component: GlassLab, meta: { title: '材质设置' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

const app = createApp(App).directive('glass', liquidGlass).use(router)
void router.isReady().then(() => app.mount('#app'))

