<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { api, ApiError } from '../api/client'
import type { SettingsData } from '../api/types'
import AppIcon from '../components/AppIcon.vue'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import EmptyState from '../components/EmptyState.vue'
import ExitButton from '../components/ExitButton.vue'
import PetSprite from '../components/pets/PetSprite.vue'
import type { SpeciesId } from '../components/pets/types'
import { useClassesStore } from '../stores/classes'
import { useToastStore } from '../stores/toast'
import { classColorHex, CLASS_COLORS } from '../utils/constants'

const classesStore = useClassesStore()
const toast = useToastStore()
const router = useRouter()

const lastClassId = ref<number | null>(null)
const backupReminder = ref(false)

async function exportBackup() {
  try {
    const res = await api.post<{ filename: string; location: string }>('/api/system/export')
    backupReminder.value = false
    toast.push(`已导出 ${res.filename}，请复制一份到第二只 U 盘或电脑。`, 'success', 6000)
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '导出失败。', 'error')
  }
}

async function dismissReminder() {
  backupReminder.value = false
  const until = new Date(Date.now() + 7 * 86400000).toISOString()
  await api.patch('/api/settings', { backup_reminder_dismissed_until: until }).catch(() => undefined)
}

const dialogOpen = ref(false)
const editingId = ref<number | null>(null)
const formName = ref('')
const formGrade = ref('')
const formColor = ref('moss')
const saving = ref(false)

const deleteTarget = ref<number | null>(null)

const isEmpty = computed(() => classesStore.loaded && classesStore.classes.length === 0)

onMounted(async () => {
  try {
    const settings = await api.get<SettingsData>('/api/settings')
    lastClassId.value = settings.last_class_id
    backupReminder.value = settings.backup_reminder_due
    await classesStore.fetchAll()
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '加载班级失败。', 'error')
  }
})

function openCreate() {
  editingId.value = null
  formName.value = ''
  formGrade.value = ''
  formColor.value = 'moss'
  dialogOpen.value = true
}

function openEdit(id: number) {
  const cls = classesStore.classes.find((c) => c.id === id)
  if (!cls) return
  editingId.value = id
  formName.value = cls.name
  formGrade.value = cls.grade ?? ''
  formColor.value = cls.color
  dialogOpen.value = true
}

async function save() {
  if (!formName.value.trim()) {
    toast.push('请填写班级名称。', 'error')
    return
  }
  saving.value = true
  try {
    if (editingId.value === null) {
      await classesStore.create(formName.value.trim(), formGrade.value.trim() || null, formColor.value)
      toast.push('班级已创建。', 'success')
    } else {
      await classesStore.update(editingId.value, {
        name: formName.value.trim(),
        grade: formGrade.value.trim() || null,
        color: formColor.value,
      })
      toast.push('已保存。', 'success')
    }
    dialogOpen.value = false
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '保存失败。', 'error')
  } finally {
    saving.value = false
  }
}

async function doDelete() {
  if (deleteTarget.value === null) return
  const cls = classesStore.classes.find((c) => c.id === deleteTarget.value)
  if (!cls) return
  try {
    await classesStore.remove(cls.id, cls.name)
    toast.push('班级已删除。', 'success')
    deleteTarget.value = null
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '删除失败。', 'error')
  }
}

function enterClass(id: number) {
  void api.patch('/api/settings', { last_class_id: id }).catch(() => undefined)
  void router.push(`/class/${id}`)
}
</script>

<template>
  <div class="classes-page">
    <header class="classes-head">
      <div>
        <h1>我的班级</h1>
        <p class="classes-sub">选一个班级，开始今天的课堂</p>
      </div>
      <div class="head-actions">
        <button type="button" class="btn btn-primary" @click="openCreate">
          <AppIcon name="plus" :size="18" />
          新建班级
        </button>
        <ExitButton />
      </div>
    </header>

    <div v-if="backupReminder" class="backup-reminder" role="status">
      <span class="reminder-icon"><AppIcon name="shield" :size="20" /></span>
      <span class="reminder-text">
        <strong>第二备份提醒</strong>
        花园数据只在这一只 U 盘上，导出一份复制到第二只 U 盘或电脑更安心。
      </span>
      <div class="reminder-actions">
        <button type="button" class="btn btn-small btn-primary" @click="exportBackup">立即导出</button>
        <button type="button" class="btn btn-small" @click="dismissReminder">下周再提醒</button>
      </div>
    </div>

    <EmptyState
      v-if="isEmpty"
      title="这个花园还没有班级"
      hint="创建第一个班级，把学生请进来，他们的宠物就会开始成长。"
      action-label="创建第一个班级"
      @action="openCreate"
    />

    <div v-else class="classes-grid">
      <article
        v-for="cls in classesStore.classes"
        :key="cls.id"
        class="class-card"
        :class="{ last: cls.id === lastClassId, archived: cls.archived }"
        :style="{ '--class-color': classColorHex(cls.color) }"
        tabindex="0"
        @click="enterClass(cls.id)"
        @keydown.enter="enterClass(cls.id)"
      >
        <div class="class-card-head">
          <span class="class-emblem" aria-hidden="true">
            <AppIcon name="leaf" :size="22" />
          </span>
          <div class="class-title">
            <h2>{{ cls.name }}</h2>
            <p class="class-grade">{{ cls.grade || '未设置年级' }}</p>
          </div>
          <span v-if="cls.archived" class="badge badge-muted">已归档</span>
          <span v-else-if="cls.id === lastClassId" class="badge">上次使用</span>
        </div>

        <div class="class-stats">
          <span class="stat-chip">
            <AppIcon name="users" :size="15" />
            {{ cls.student_count }} 名学生
          </span>
          <span v-if="!cls.archived && cls.student_count" class="stat-chip">
            <AppIcon name="sparkles" :size="15" />
            本周表扬覆盖 {{ Math.round(cls.weekly_coverage * 100) }}%
          </span>
        </div>

        <div class="class-previews" aria-hidden="true">
          <PetSprite
            v-for="sp in cls.preview_species"
            :key="sp"
            :species="sp as SpeciesId"
            :level="2"
            state="idle"
            :seed="`${cls.id}-${sp}`"
            :size="56"
            decorative
          />
          <span v-if="!cls.preview_species.length" class="preview-empty">宠物们正等着搬进来</span>
        </div>

        <div class="class-actions" @click.stop>
          <button type="button" class="btn btn-small class-enter" @click="enterClass(cls.id)">
            进入课堂
            <AppIcon name="arrow-left" :size="15" class="flip" />
          </button>
          <button type="button" class="btn btn-small btn-ghost" @click="openEdit(cls.id)">编辑</button>
          <button
            type="button" class="btn btn-small btn-ghost btn-ghost-danger"
            :disabled="cls.archived"
            :title="cls.archived ? '已归档班级请先取消归档' : undefined"
            @click="deleteTarget = cls.id"
          >
            删除
          </button>
        </div>
      </article>
    </div>

    <Teleport to="body">
      <div v-if="dialogOpen" class="dialog-mask" @click.self="dialogOpen = false">
        <div class="dialog" role="dialog" aria-modal="true" :aria-label="editingId ? '编辑班级' : '新建班级'">
          <h2>{{ editingId ? '编辑班级' : '新建班级' }}</h2>
          <div class="field">
            <label for="class-name">班级名称</label>
            <input id="class-name" v-model="formName" class="input" maxlength="30" />
          </div>
          <div class="field">
            <label for="class-grade">年级（可选）</label>
            <input id="class-grade" v-model="formGrade" class="input" maxlength="30" placeholder="例如：三年级" />
          </div>
          <div class="field">
            <label>班级颜色</label>
            <div class="color-row">
              <button
                v-for="c in CLASS_COLORS"
                :key="c.id"
                type="button"
                class="color-chip"
                :class="{ active: formColor === c.id }"
                :style="{ background: c.hex }"
                :aria-label="c.label"
                :aria-pressed="formColor === c.id"
                @click="formColor = c.id"
              />
            </div>
          </div>
          <div class="dialog-actions">
            <button type="button" class="btn" @click="dialogOpen = false">取消</button>
            <button type="button" class="btn btn-primary" :disabled="saving" @click="save">
              保存
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <ConfirmDialog
      :open="deleteTarget !== null"
      title="删除班级"
      message="删除班级会一并删除所有学生、积分事件和图鉴进度，此操作不可恢复。建议先在设置页导出备份。"
      confirm-label="确认删除"
      danger
      :require-text="classesStore.classes.find((c) => c.id === deleteTarget)?.name"
      @confirm="doDelete"
      @cancel="deleteTarget = null"
    />
  </div>
</template>

<style scoped>
.classes-page {
  max-width: 1180px;
  padding: 36px 40px 48px;
}

.classes-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}

.classes-head h1 {
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.classes-sub {
  margin-top: 6px;
  color: var(--ink-soft);
  font-size: 15px;
}

.head-actions {
  display: flex;
  gap: 10px;
  align-items: center;
}

.backup-reminder {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  margin-bottom: 22px;
  padding: 16px 18px;
  border: 1px solid oklch(0.87 0.07 85);
  border-radius: var(--radius-md);
  background: var(--warning-soft);
}

.reminder-icon {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: var(--surface);
  color: var(--warning);
}

.reminder-text {
  flex: 1;
  min-width: 240px;
  color: oklch(0.4 0.06 70);
  font-size: 14px;
  line-height: 1.5;
}

.reminder-text strong {
  margin-right: 8px;
  color: oklch(0.34 0.07 65);
}

.reminder-actions {
  display: flex;
  gap: 8px;
}

.classes-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 18px;
}

.class-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  background: var(--surface);
  box-shadow: var(--shadow-card);
  cursor: pointer;
  transition:
    transform 0.18s var(--ease-out),
    box-shadow 0.18s var(--ease-out),
    border-color 0.18s var(--ease-out);
}

.class-card:hover {
  transform: translateY(-3px);
  border-color: var(--line-strong);
  box-shadow: var(--shadow-pop);
}

.class-card.last {
  border-color: color-mix(in oklch, var(--class-color) 55%, var(--surface));
  box-shadow:
    0 0 0 2px color-mix(in oklch, var(--class-color) 22%, transparent),
    var(--shadow-card);
}

.class-card.archived {
  opacity: 0.78;
}

.class-card-head {
  display: flex;
  align-items: center;
  gap: 12px;
}

.class-emblem {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  flex-shrink: 0;
  border-radius: 14px;
  background: color-mix(in oklch, var(--class-color) 16%, var(--surface));
  color: color-mix(in oklch, var(--class-color) 82%, black);
}

.class-title {
  flex: 1;
  min-width: 0;
}

.class-title h2 {
  overflow: hidden;
  font-size: 19px;
  font-weight: 800;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.class-grade {
  margin-top: 2px;
  color: var(--ink-faint);
  font-size: 13px;
}

.badge-muted {
  background: var(--surface-sunken);
  color: var(--ink-soft);
}

.class-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.stat-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  background: var(--surface-sunken);
  color: var(--ink-soft);
  font-size: 12px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.class-previews {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 6px;
  min-height: 78px;
  padding: 8px 10px 4px;
  border-radius: var(--radius-md);
  background:
    radial-gradient(120% 90% at 50% 100%, color-mix(in oklch, var(--class-color) 14%, transparent), transparent 70%),
    var(--surface-sunken);
}

.preview-empty {
  padding-bottom: 22px;
  color: var(--ink-faint);
  font-size: 13px;
}

.class-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  padding-top: 4px;
}

.class-enter {
  margin-right: auto;
  border-color: transparent;
  background: var(--moss-soft);
  color: var(--moss-deep);
}

.class-enter:hover:not(:disabled) {
  border-color: var(--moss);
  background: var(--moss);
  color: #fff;
}

.flip {
  transform: rotate(180deg);
}

.btn-ghost-danger {
  color: var(--danger);
}

.btn-ghost-danger:hover:not(:disabled) {
  background: var(--danger-soft);
  color: var(--danger);
}

.color-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.color-chip {
  width: 38px;
  height: 38px;
  border: 3px solid var(--surface);
  border-radius: 50%;
  box-shadow: 0 0 0 1px var(--line-strong);
  transition: transform 0.15s var(--ease-out), box-shadow 0.15s var(--ease-out);
}

.color-chip:hover {
  transform: scale(1.06);
}

.color-chip.active {
  box-shadow: 0 0 0 2px var(--ink);
}

@media (max-width: 599px) {
  .classes-page {
    padding: 24px 18px 32px;
  }

  .classes-head {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
