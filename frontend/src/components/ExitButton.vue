<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

import { api, ApiError } from '../api/client'
import { useToastStore } from '../stores/toast'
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
        <p class="exited-title">🌱 宠物园已关闭</p>
        <p>数据已保存到 U 盘，现在可以拔下 U 盘了。</p>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.exit-btn {
  min-height: 56px;
  padding: 0 22px;
  font-size: 17px;
}

.exited-mask {
  position: fixed;
  inset: 0;
  z-index: 200;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--paper);
}

.exited-card {
  text-align: center;
  font-size: 20px;
  color: var(--ink-soft);
}

.exited-title {
  margin-bottom: 10px;
  font-size: 34px;
  font-weight: 700;
  color: var(--moss-deep);
}
</style>
