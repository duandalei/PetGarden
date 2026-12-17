import { createRouter, createWebHistory } from 'vue-router'

import ClassesView from './views/ClassesView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: ClassesView },
    {
      path: '/class/:id',
      component: () => import('./views/ClassView.vue'),
      meta: { bare: true }, // 课堂全屏：不占侧栏，一屏排满
    },
    {
      path: '/display/:id',
      component: () => import('./views/DisplayView.vue'),
      meta: { bare: true },
    },
    {
      path: '/ritual/:id',
      component: () => import('./views/RitualView.vue'),
      meta: { bare: true },
    },
    {
      path: '/reports/:id',
      component: () => import('./views/ReportsView.vue'),
      meta: { bare: true },
    },
    {
      path: '/settings',
      component: () => import('./views/SettingsView.vue'),
    },
    {
      path: '/:pathMatch(.*)*',
      component: () => import('./views/NotFoundView.vue'),
      meta: { bare: true },
    },
  ],
})

// 懒加载 chunk 失败（如服务刚重启）时不要静默空白：自动刷新一次恢复。
router.onError((error) => {
  if (String(error).includes('Failed to fetch dynamically imported module')) {
    window.location.reload()
  }
})
window.addEventListener('vite:preloadError', () => {
  window.location.reload()
})

export default router