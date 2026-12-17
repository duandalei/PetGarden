<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

import { api, ApiError } from '../api/client'
import { useToastStore } from '../stores/toast'
import AppIcon from './AppIcon.vue'
import ConfirmDialog from './ConfirmDialog.vue'

const toast = useToastStore()
const confirmOpen = ref(false)
const exiting = ref(false)
const exited = ref(false)

function requestExit() {
  if (!exited.value) confirmOpen.value = true
}

async function doExit() {
  confirmOpen.value = false
  exiting.value = true
  try {
    const res = await api.post<{ ok: boolean; managed: boolean; message?: string }>(
      '/api/system/shutdown',
    )
    if (res.managed) {
      exited.value = true
    } else {
      toast.push(res.message ?? '开发模式：请手动停止服务。', 'info', 4000)
    }
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '退出失败，请重试。', 'error')
  } finally {
    exiting.value = false
  }
}

onMounted(() => window.addEventListener('petgarden:request-exit', requestExit))
onBeforeUnmount(() => window.removeEventListener('petgarden:request-exit', requestExit))
</script>

<template>
  <button
    type="button"
    class="btn exit-btn"
    :disabled="exiting || exited"
    aria-label="退出宠物园"
    @click="requestExit"
  >
    <AppIcon name="logout" :size="16" />
    退出
  </button>

  <ConfirmDialog
    :open="confirmOpen"
    title="下课啦，关闭宠物园？"
    message="关闭后就可以拔下 U 盘带走，数据都保存在 U 盘里。"
    confirm-label="关闭宠物园"
    @confirm="doExit"
    @cancel="confirmOpen = false"
  />

  <Teleport to="body">
    <div v-if="exited" class="exited-mask" role="status">
      <div class="exited-card">
        <span class="exited-icon"><AppIcon name="leaf" :size="34" /></span>
        <p class="exited-title">宠物园已关闭</p>
        <p>数据已保存到 U 盘，现在可以拔下 U 盘了。</p>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.exit-btn {
  min-height: 46px;
  padding: 0 14px;
  border-color: transparent;
  background: var(--surface);
  color: var(--ink-soft);
  font-size: 14px;
}

.exit-btn:hover:not(:disabled) {
  border-color: var(--line-strong);
  background: var(--surface);
  color: var(--danger);
}

.exited-mask {
  position: fixed;
  inset: 0;
  z-index: 300;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--paper);
}

.exited-card {
  text-align: center;
  font-size: 18px;
  color: var(--ink-soft);
}

.exited-icon {
  display: inline-grid;
  place-items: center;
  width: 72px;
  height: 72px;
  margin-bottom: 16px;
  border-radius: 22px;
  background: var(--moss-soft);
  color: var(--moss);
}

.exited-title {
  margin-bottom: 8px;
  font-size: 30px;
  font-weight: 800;
  color: var(--moss-deep);
}
</style>
