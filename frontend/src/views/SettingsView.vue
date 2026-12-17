<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api, ApiError } from '../api/client'
import type { BackupInfo, SettingsData } from '../api/types'
import { useToastStore } from '../stores/toast'
import AppIcon from '../components/AppIcon.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import ExitButton from '../components/ExitButton.vue'
import { useReducedMotion } from '../composables/useReducedMotion'

const toast = useToastStore()
const { applyPreference } = useReducedMotion()

const settings = ref<SettingsData | null>(null)
const motionPref = ref<'system' | 'reduced'>('system')

const backups = ref<BackupInfo[]>([])
const restoreTarget = ref<BackupInfo | null>(null)
const importFile = ref<File | null>(null)
const importConfirm = ref('')
const importing = ref(false)
const logLines = ref<string[]>([])
const logsOpen = ref(false)

async function toggleLogs() {
  logsOpen.value = !logsOpen.value
  if (logsOpen.value) {
    try {
      logLines.value = (await api.get<{ lines: string[] }>('/api/system/logs?lines=120')).lines
    } catch {
      logLines.value = ['日志读取失败。']
    }
  }
}

async function exportDiagnostics() {
  try {
    const res = await api.post<{ filename: string; location: string }>('/api/system/diagnostics')
    toast.push(`诊断包已导出到 ${res.location}（${res.filename}），不含学生姓名与分数。`, 'success', 6000)
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '导出失败。', 'error')
  }
}

onMounted(async () => {
  try {
    const data = await api.get<SettingsData>('/api/settings')
    settings.value = data
    motionPref.value = data.motion_pref
    await loadBackups()
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '加载设置失败。', 'error')
  }
})

async function saveProfile() {
  try {
    const data = await api.patch<SettingsData>('/api/settings', {
      motion_pref: motionPref.value,
    })
    settings.value = data
    applyPreference(data.motion_pref)
    toast.push('设置已保存。', 'success')
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '保存失败。', 'error')
  }
}

async function exportData() {
  try {
    const res = await api.post<{ filename: string; location: string }>('/api/system/export')
    toast.push(`已导出到 ${res.location}（${res.filename}）。文件含学生姓名，请妥善保管。`, 'success', 6000)
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '导出失败，请重试。', 'error')
  }
}

async function loadBackups() {
  try {
    backups.value = (await api.get<{ backups: BackupInfo[] }>('/api/system/backups')).backups
  } catch {
    backups.value = []
  }
}

async function manualBackup() {
  try {
    const res = await api.post<{ backup: BackupInfo }>('/api/system/backups')
    toast.push(`已备份：${backupLabel(res.backup)}`, 'success')
    await loadBackups()
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '备份失败。', 'error')
  }
}

async function doRestore() {
  const target = restoreTarget.value
  restoreTarget.value = null
  if (!target) return
  try {
    await api.post('/api/system/restore', { filename: target.filename })
    toast.push('已恢复到所选备份，即将刷新。', 'success')
    window.setTimeout(() => window.location.reload(), 800)
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '恢复失败，当前数据未改动。', 'error')
  }
}

function backupLabel(b: BackupInfo): string {
  const when = b.modified_at ? new Date(b.modified_at).toLocaleString('zh-CN') : '未知时间'
  const counts =
    b.class_count === null ? '无法读取' : `${b.class_count} 个班级 · ${b.student_count} 名学生`
  return `${when}（${counts}）${b.valid ? '' : ' · 已损坏'}`
}

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  importFile.value = input.files?.[0] ?? null
}

async function importData() {
  if (!importFile.value) {
    toast.push('请先选择备份文件。', 'error')
    return
  }
  if (importConfirm.value !== 'REPLACE') {
    toast.push('请输入 REPLACE 确认替换全部数据。', 'error')
    return
  }
  importing.value = true
  try {
    const text = await importFile.value.text()
    const backup = JSON.parse(text) as unknown
    await api.post('/api/import', { confirm: 'REPLACE', backup })
    toast.push('导入完成，即将刷新页面。', 'success')
    window.setTimeout(() => window.location.reload(), 800)
  } catch (err) {
    if (err instanceof SyntaxError) {
      toast.push('文件不是有效的 JSON。', 'error')
    } else {
      toast.push(err instanceof ApiError ? err.message : '导入失败。', 'error')
    }
  } finally {
    importing.value = false
  }
}
</script>

<template>
  <div class="settings-page">
    <header class="settings-head">
      <div>
        <h1>设置</h1>
        <p class="settings-sub">动效偏好、数据备份与故障排查</p>
      </div>
      <ExitButton />
    </header>

    <p v-if="settings?.startup_notice" class="startup-notice" role="status">
      <AppIcon name="bulb" :size="18" />
      <span>{{ settings.startup_notice }}</span>
    </p>

    <section class="settings-section">
      <header class="section-head">
        <span class="section-icon"><AppIcon name="sparkles" :size="18" /></span>
        <h2>偏好</h2>
      </header>
      <div class="field">
        <label for="motion-pref">动效</label>
        <select id="motion-pref" v-model="motionPref" class="select">
          <option value="system">跟随系统</option>
          <option value="reduced">减少动效</option>
        </select>
      </div>
      <p class="settings-note">大屏固定按座位展示，不显示分数与排名。</p>
      <button type="button" class="btn btn-primary" @click="saveProfile">保存</button>
    </section>

    <section class="settings-section">
      <header class="section-head">
        <span class="section-icon"><AppIcon name="archive" :size="18" /></span>
        <h2>数据与备份</h2>
      </header>
      <p class="data-location">
        <AppIcon name="shield" :size="15" />
        {{ settings?.data_location }}
      </p>
      <div class="settings-row">
        <button type="button" class="btn" @click="exportData">
          <AppIcon name="download" :size="16" />
          导出到 U 盘
        </button>
        <button type="button" class="btn" @click="manualBackup">
          <AppIcon name="plus" :size="16" />
          立即备份
        </button>
      </div>

      <h3 class="backup-title">自动备份（点按可恢复）</h3>
      <p v-if="backups.length === 0" class="settings-note">还没有备份，程序会在使用中自动备份。</p>
      <ul v-else class="backup-list">
        <li v-for="b in backups" :key="b.filename">
          <span class="backup-label">{{ backupLabel(b) }}</span>
          <button
            type="button"
            class="btn btn-small"
            :disabled="!b.valid"
            @click="restoreTarget = b"
          >
            恢复
          </button>
        </li>
      </ul>

      <div class="import-box">
        <h3>从备份文件导入</h3>
        <p class="settings-note">导入会替换当前全部数据，建议先导出备份。导入前会自动备份当前数据。</p>
        <input
          class="file-input" type="file" accept="application/json,.json"
          aria-label="选择备份文件" @change="onFileChange"
        />
        <div class="field import-confirm-field">
          <label for="import-confirm">输入 REPLACE 以确认</label>
          <input id="import-confirm" v-model="importConfirm" class="input" autocomplete="off" />
        </div>
        <button type="button" class="btn btn-danger" :disabled="importing" @click="importData">
          导入并替换
        </button>
      </div>
    </section>

    <section class="settings-section">
      <header class="section-head">
        <span class="section-icon"><AppIcon name="shield" :size="18" /></span>
        <h2>第二备份与故障排查</h2>
      </header>
      <p v-if="settings?.backup_reminder_due" class="settings-note reminder-note">
        距上次导出已超过一周，建议导出一份复制到第二只 U 盘或电脑。
      </p>
      <p v-else class="settings-note">上次导出：{{ settings?.last_export_at?.slice(0, 10) ?? '暂无' }}</p>
      <div class="settings-row">
        <button type="button" class="btn" @click="exportData">导出第二备份</button>
        <button type="button" class="btn" @click="exportDiagnostics">一键导出诊断包</button>
        <button
          type="button" class="btn btn-ghost log-toggle" :aria-expanded="logsOpen"
          @click="toggleLogs"
        >
          {{ logsOpen ? '收起日志' : '查看最近日志' }}
        </button>
      </div>
      <pre v-if="logsOpen" class="log-view">{{ logLines.join('\n') || '暂无日志。' }}</pre>
      <p class="settings-note">诊断包只含版本、数量统计与日志，不含学生姓名和分数明细，可放心发给维护者。</p>
    </section>

    <section class="settings-section about-section">
      <div>
        <h2>PetGarden</h2>
        <p class="settings-note">
          v{{ settings?.version }}（构建于 {{ settings?.build_time }}）。数据保存在 U 盘里，不联网、不上传。
        </p>
      </div>
      <AppIcon name="leaf" :size="28" class="about-leaf" />
    </section>

    <ConfirmDialog
      :open="restoreTarget !== null"
      title="恢复到这个备份？"
      :message="restoreTarget ? `将回到 ${backupLabel(restoreTarget)} 的状态。恢复前会自动再备份当前数据。` : ''"
      confirm-label="恢复"
      @confirm="doRestore"
      @cancel="restoreTarget = null"
    />
  </div>
</template>

<style scoped>
.settings-page {
  max-width: 780px;
  padding: 36px 40px 56px;
}

.settings-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
}

.settings-head h1 {
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.settings-sub {
  margin-top: 6px;
  color: var(--ink-soft);
  font-size: 15px;
}

.startup-notice {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 16px;
  padding: 12px 16px;
  border: 1px solid oklch(0.87 0.07 85);
  border-radius: var(--radius-md);
  background: var(--warning-soft);
  color: oklch(0.38 0.06 70);
  font-size: 14px;
}

.settings-section {
  margin-bottom: 16px;
  padding: 22px 24px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
}

.section-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
}

.section-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--moss-soft);
  color: var(--moss-deep);
}

.settings-section h2 {
  font-size: 18px;
  font-weight: 800;
}

.data-location {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 14px;
  padding: 9px 12px;
  border-radius: 10px;
  background: var(--surface-sunken);
  color: var(--ink-soft);
  font-size: 13px;
  word-break: break-all;
}

.settings-note {
  margin-bottom: 12px;
  color: var(--ink-soft);
  font-size: 13.5px;
  line-height: 1.7;
}

.settings-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 18px;
}

.log-toggle {
  border-color: transparent;
}

.backup-title {
  margin: 4px 0 10px;
  font-size: 15px;
  font-weight: 800;
}

.backup-list {
  display: grid;
  gap: 6px;
  margin: 0 0 18px;
  padding: 0;
  list-style: none;
}

.backup-list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 8px 8px 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  color: var(--ink-soft);
  font-size: 14px;
}

.backup-label {
  min-width: 0;
  font-variant-numeric: tabular-nums;
}

.import-box {
  padding: 16px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-md);
  background: var(--surface-sunken);
}

.import-box h3 {
  margin-bottom: 4px;
  font-size: 15px;
  font-weight: 800;
}

.file-input {
  display: block;
  width: 100%;
  margin-bottom: 12px;
  padding: 10px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-sm);
  background: var(--surface);
  font-size: 13px;
}

.import-confirm-field {
  max-width: 280px;
  margin-bottom: 12px;
}

.reminder-note {
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--warning-soft);
  color: oklch(0.38 0.06 70);
}

.log-view {
  max-height: 320px;
  margin: 0 0 12px;
  overflow: auto;
  padding: 14px;
  border-radius: var(--radius-sm);
  background: var(--sidebar);
  color: oklch(0.9 0.02 155);
  font-family: ui-monospace, 'Cascadia Mono', Consolas, monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
}

.about-section {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  background: var(--sidebar);
  border-color: transparent;
  color: var(--on-sidebar);
}

.about-section h2 {
  color: var(--on-sidebar);
  font-size: 20px;
  letter-spacing: -0.01em;
}

.about-section .settings-note {
  margin: 4px 0 0;
  color: var(--on-sidebar-soft);
}

.about-leaf {
  color: oklch(0.75 0.12 145);
  flex-shrink: 0;
}

@media (max-width: 599px) {
  .settings-page {
    padding: 24px 16px 40px;
  }
}
</style>
