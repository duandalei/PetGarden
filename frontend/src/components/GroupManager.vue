<script setup lang="ts">
import { computed, ref } from 'vue'

import { api, ApiError } from '../api/client'
import type { EcologyData, Student } from '../api/types'
import { useToastStore } from '../stores/toast'
import { classColorHex } from '../utils/constants'

const props = defineProps<{
  open: boolean
  classId: number
  students: Student[]
  ecology: EcologyData | null
}>()
const emit = defineEmits<{ close: []; changed: [] }>()

const toast = useToastStore()
const selectedStudent = ref<number | null>(null)
const newName = ref('')
const autoCount = ref(6)
const busy = ref(false)

const groups = computed(() => props.ecology?.groups ?? [])
const ungrouped = computed(() => props.students.filter((s) => !s.group_id))
const byId = computed(() => new Map(props.students.map((s) => [s.id, s])))

async function run(fn: () => Promise<unknown>, ok?: string) {
  busy.value = true
  try {
    await fn()
    if (ok) toast.push(ok, 'success')
    emit('changed')
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  } finally {
    busy.value = false
  }
}

function pickStudent(id: number) {
  selectedStudent.value = selectedStudent.value === id ? null : id
}

async function assignTo(groupId: number | null) {
  if (selectedStudent.value === null) {
    toast.push('先点选一位学生，再点小组。', 'error')
    return
  }
  const sid = selectedStudent.value
  selectedStudent.value = null
  await run(() =>
    api.post(`/api/classes/${props.classId}/groups/assign`, {
      student_id: sid,
      group_id: groupId,
    }),
  )
}

async function createGroup() {
  if (!newName.value.trim()) return
  const name = newName.value.trim()
  newName.value = ''
  await run(() => api.post(`/api/classes/${props.classId}/groups`, { name }), '小组已创建。')
}

async function autoGroup() {
  await run(
    () => api.post(`/api/classes/${props.classId}/groups/auto`, { group_count: autoCount.value }),
    '已按座位自动分组。',
  )
}

async function renameGroup(id: number, name: string) {
  const trimmed = name.trim()
  if (!trimmed) return
  await run(() => api.patch(`/api/groups/${id}`, { name: trimmed }))
}

async function deleteGroup(id: number) {
  await run(() => api.delete(`/api/groups/${id}`), '小组已删除，成员回到未分组。')
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="dialog-mask" @click.self="emit('close')">
      <div class="dialog group-dialog" role="dialog" aria-modal="true" aria-label="小组管理">
        <h2>小组管理</h2>
        <p class="hint">点选一位学生，再点目标小组即可分配；点「未分组」可移出小组。</p>

        <div class="auto-row">
          <label>
            自动分成
            <input v-model.number="autoCount" class="input auto-num" type="number" min="1" max="12" />
            组（按座位蛇形分配）
          </label>
          <button type="button" class="btn" :disabled="busy" @click="autoGroup">自动分组</button>
        </div>
        <div class="auto-row">
          <input v-model="newName" class="input" placeholder="新小组名称，如：彩虹组" maxlength="20" />
          <button type="button" class="btn" :disabled="busy || !newName.trim()" @click="createGroup">
            建组
          </button>
        </div>

        <div class="group-columns">
          <section class="group-col ungrouped" @click="assignTo(null)">
            <h3>未分组（{{ ungrouped.length }}）</h3>
            <button
              v-for="s in ungrouped" :key="s.id" type="button" class="chip"
              :class="{ selected: selectedStudent === s.id }"
              @click.stop="pickStudent(s.id)"
            >
              {{ s.name }}
            </button>
            <p v-if="ungrouped.length === 0" class="empty">全部分好啦</p>
          </section>

          <section
            v-for="g in groups" :key="g.id" class="group-col"
            :style="{ '--group-color': classColorHex(g.color) }" @click="assignTo(g.id)"
          >
            <div class="group-head">
              <span class="group-dot" aria-hidden="true" />
              <input
                class="group-name" :value="g.name" maxlength="20" aria-label="小组名称"
                @click.stop @change="renameGroup(g.id, ($event.target as HTMLInputElement).value)"
              />
              <span class="stage">{{ g.stage_name }}</span>
              <button
                type="button" class="btn btn-small danger" :disabled="busy"
                @click.stop="deleteGroup(g.id)"
              >
                删除
              </button>
            </div>
            <button
              v-for="mid in g.member_ids" :key="mid" type="button" class="chip"
              :class="{ selected: selectedStudent === mid }"
              @click.stop="pickStudent(mid)"
            >
              {{ byId.get(mid)?.name ?? mid }}
            </button>
            <p v-if="g.member_ids.length === 0" class="empty">点这里放入选中的学生</p>
          </section>
        </div>

        <div class="dialog-actions">
          <button type="button" class="btn btn-primary" @click="emit('close')">完成</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.group-dialog {
  width: min(980px, 94vw);
  max-height: 90dvh;
  overflow-y: auto;
}
.hint {
  color: var(--ink-soft);
  font-size: 13px;
  line-height: 1.6;
}
.auto-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin: 10px 0;
}
.auto-num {
  width: 76px;
}
.group-columns {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 12px;
  margin-top: 14px;
}
.group-col {
  min-height: 120px;
  padding: 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface-sunken);
  cursor: pointer;
  transition: border-color 0.15s var(--ease-out), background-color 0.15s var(--ease-out);
}
.group-col:hover {
  border-color: var(--line-strong);
  background: var(--surface);
}
.group-dot {
  width: 10px;
  height: 10px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--group-color, var(--moss));
}
.group-col h3 {
  margin: 0 0 10px;
  font-size: 15px;
}
.group-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
}
.group-name {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  padding: 4px 8px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  font-weight: 700;
  font-size: 15px;
}
.group-name:focus {
  border-color: var(--line);
  background: var(--surface);
}
.stage {
  color: var(--moss-deep);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}
.chip {
  min-height: 48px;
  margin: 0 6px 8px 0;
  padding: 8px 15px;
  border: 1px solid var(--line-strong);
  border-radius: var(--radius-pill);
  background: var(--surface);
  font-size: 14px;
  font-weight: 600;
}
.chip:hover {
  border-color: var(--moss);
}
.chip.selected {
  border-color: var(--moss);
  background: var(--moss);
  color: #fff;
  font-weight: 700;
}
.empty {
  color: var(--ink-faint);
  font-size: 13px;
}
.danger {
  color: var(--danger);
}
</style>
