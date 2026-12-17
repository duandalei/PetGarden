<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { api } from './api/client'
import type { SettingsData } from './api/types'
import AppShell from './components/AppShell.vue'
import ToastHost from './components/ToastHost.vue'
import { useReducedMotion } from './composables/useReducedMotion'

const route = useRoute()
const { applyPreference, systemReduced } = useReducedMotion()

const bare = computed(() => route.meta.bare === true)
const startupNotice = ref<string | null>(null)

onMounted(async () => {
  try {
    const settings = await api.get<SettingsData>('/api/settings')
    applyPreference(settings.motion_pref)
    startupNotice.value = settings.startup_notice
    return
  } catch {
    // 忽略，退回系统偏好
  }
  document.documentElement.dataset.motion = systemReduced.value ? 'reduced' : 'normal'
})
</script>

<template>
  <AppShell v-if="!bare">
    <RouterView />
  </AppShell>
  <RouterView v-else />
  <div v-if="startupNotice" class="startup-banner" role="status">
    <span>{{ startupNotice }}</span>
    <button type="button" class="btn btn-small" @click="startupNotice = null">知道了</button>
  </div>
  <ToastHost />
</template>

<style scoped>
.startup-banner {
  position: fixed;
  left: 50%;
  bottom: 24px;
  z-index: 120;
  display: flex;
  align-items: center;
  gap: 16px;
  max-width: min(860px, 92vw);
  padding: 14px 18px;
  border-radius: 16px;
  background: var(--surface);
  box-shadow: var(--shadow-pop);
  font-size: 16px;
  color: var(--ink-soft);
  transform: translateX(-50%);
}
</style>
