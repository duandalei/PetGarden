<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, ApiError } from '../api/client'
import type { BatchScoreResponse, BulkPreviewItem, BulkResult, ClassSummary, EcologyData, FairnessItem, SettingsData, Student } from '../api/types'
import CelebrationOverlay from '../components/CelebrationOverlay.vue'
import EmptyState from '../components/EmptyState.vue'
import GardenScene from '../components/GardenScene.vue'
import GroupManager from '../components/GroupManager.vue'
import SeatMap from '../components/SeatMap.vue'
import ExitButton from '../components/ExitButton.vue'
import ReasonSheet from '../components/ReasonSheet.vue'
import RollcallOverlay from '../components/RollcallOverlay.vue'
import StudentCard from '../components/StudentCard.vue'
import StudentDrawer from '../components/StudentDrawer.vue'
import { useCatalogStore } from '../stores/catalog'
import { useRosterStore } from '../stores/roster'
import { useToastStore } from '../stores/toast'
import { useScoring } from '../composables/useScoring'
import { formatDelta } from '../utils/format'
import { computeFitGrid } from '../utils/fitGrid'

const route = useRoute()
const router = useRouter()
const roster = useRosterStore()
const catalog = useCatalogStore()
const toast = useToastStore()
const celebration = ref<{ title: string; subtitle: string } | null>(null)
const scoring = useScoring((res) => {
  celebration.value = {
    title: `本周事件完成：${res.weekly_event?.name ?? ''}`,
    subtitle: '花园里长出了新伙伴，大家一起庆祝吧！',
  }
  void fetchEcology()
})

const classId = computed(() => Number(route.params.id))
const classInfo = ref<ClassSummary | null>(null)
const loading = ref(true)
const loadError = ref('')

const search = ref('')
const sort = ref('seat')
const drawerStudentId = ref<number | null>(null)
const drawerOpen = ref(false)
const rollcallOpen = ref(false)
const addOpen = ref(false)
const addTab = ref<'single' | 'bulk'>('single')
const reasonState = ref<{ student: Student; direction: 1 | -1 } | null>(null)

const singleName = ref('')
const singleNo = ref('')
const singleSeat = ref('')
const singleSpecies = ref('')
const singlePetName = ref('')
const bulkText = ref('')
const bulkPreview = ref<BulkResult | null>(null)
const adding = ref(false)

const motionPref = ref<'system' | 'reduced'>('system')
const ecology = ref<EcologyData | null>(null)
const fairness = ref<FairnessItem[]>([])
const viewMode = ref<'grid' | 'groups' | 'seat'>('grid')
const groupMgrOpen = ref(false)
const batchUndoIds = ref<number[]>([])
const archived = computed(() => classInfo.value?.archived ?? false)

const gridEl = ref<HTMLElement | null>(null)
const gridSize = ref({ width: 1600, height: 760 })
let gridObserver: ResizeObserver | undefined
const fit = computed(() =>
  computeFitGrid(students.value.length, gridSize.value.width, gridSize.value.height),
)

const students = computed(() => roster.studentsOf(classId.value))

let searchTimer: number | undefined

watch([search, sort], () => {
  window.clearTimeout(searchTimer)
  searchTimer = window.setTimeout(() => {
    void api
      .patch('/api/settings', { class_sort: { class_id: classId.value, sort: sort.value } })
      .catch(() => undefined)
    void refresh()
  }, 200)
})

async function refresh() {
  loadError.value = ''
  try {
    await roster.fetchStudents(classId.value, sort.value, search.value)
  } catch (err) {
    loadError.value = err instanceof ApiError ? err.message : '加载失败。'
  }
}

async function fetchEcology() {
  try {
    ecology.value = await api.get<EcologyData>(`/api/classes/${classId.value}/ecology`)
    const f = await api.get<{ items: FairnessItem[] }>(`/api/classes/${classId.value}/fairness`)
    fairness.value = f.items
  } catch {
    // 生态数据加载失败不挡课堂主流程
  }
}

async function swapEvent() {
  try {
    const res = await api.post<{ weekly_event: EcologyData['weekly_event'] }>(
      `/api/classes/${classId.value}/weekly-event/swap`,
    )
    if (ecology.value) ecology.value.weekly_event = res.weekly_event
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  }
}

async function toggleEventDisabled() {
  const ev = ecology.value?.weekly_event
  if (!ev) return
  try {
    const res = await api.post<{ weekly_event: EcologyData['weekly_event'] }>(
      `/api/classes/${classId.value}/weekly-event/${ev.disabled ? 'enable' : 'disable'}`,
    )
    if (ecology.value) ecology.value.weekly_event = res.weekly_event
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  }
}

async function dismissFairness(item: FairnessItem) {
  fairness.value = fairness.value.filter((i) => i.key !== item.key)
  await api
    .post(`/api/classes/${classId.value}/fairness/dismiss`, { key: item.key })
    .catch(() => undefined)
}

async function batchPraise(scope: 'class' | 'group', groupId?: number) {
  try {
    const res = await api.post<BatchScoreResponse>(`/api/classes/${classId.value}/score-batch`, {
      scope,
      group_id: groupId ?? null,
      delta: 1,
      reason: '小组合作',
    })
    res.students.forEach((st) => {
      roster.replaceStudent(st)
      roster.setReaction(st.id, 'jump')
    })
    batchUndoIds.value = res.event_ids
    toast.push(`已表扬 ${res.count} 位同学。`, 'success')
    if (res.event_just_completed) {
      celebration.value = {
        title: `本周事件完成：${res.weekly_event.name}`,
        subtitle: '花园里长出了新伙伴，大家一起庆祝吧！',
      }
    }
    await fetchEcology()
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  }
}

async function undoBatch() {
  try {
    const res = await api.post<{ students: Student[] }>('/api/score-events/batch-undo', {
      event_ids: batchUndoIds.value,
    })
    res.students.forEach((st) => roster.replaceStudent(st))
    batchUndoIds.value = []
    toast.push('已撤销整批表扬。', 'success')
    await fetchEcology()
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  }
}

onMounted(async () => {
  loading.value = true
  try {
    const [clsRes] = await Promise.all([
      api.get<{ class: ClassSummary }>(`/api/classes/${classId.value}`),
      catalog.ensure(),
    ])
    classInfo.value = clsRes.class
    const settings = await api.get<SettingsData>('/api/settings')
    motionPref.value = settings.motion_pref
    sort.value = settings.class_sorts[String(classId.value)] === 'name' ? 'name' : 'seat'
    await api.patch('/api/settings', { last_class_id: classId.value }).catch(() => undefined)
    await refresh()
    await fetchEcology()
  } catch (err) {
    loadError.value = err instanceof ApiError ? err.message : '加载失败，请重试。'
  } finally {
    loading.value = false
  }
})

function onReason(student: Student, direction: 1 | -1) {
  reasonState.value = { student, direction }
}

async function onReasonPick(reason: string) {
  const state = reasonState.value
  reasonState.value = null
  if (state) {
    await scoring.apply(state.student, state.direction, reason || undefined)
    void fetchEcology()
  }
}

async function togglePresent(student: Student) {
  try {
    const res = await api.patch<{ student: Student }>(`/api/students/${student.id}`, {
      is_present: !student.is_present,
    })
    roster.replaceStudent(res.student)
    toast.push(
      res.student.is_present ? `${student.name} 已恢复出勤。` : `${student.name} 已标记请假，宠物休息中。`,
      'success',
    )
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  }
}

watch(gridEl, (el) => {
  if (el && typeof ResizeObserver !== 'undefined') {
    gridObserver = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect
      if (rect) gridSize.value = { width: rect.width, height: rect.height }
    })
    gridObserver.observe(el)
  }
})

onBeforeUnmount(() => gridObserver?.disconnect())

function openDrawer(student: Student) {
  drawerStudentId.value = student.id
  drawerOpen.value = true
}

function openAdd() {
  addOpen.value = true
  addTab.value = 'single'
  singleName.value = ''
  singleNo.value = ''
  singleSeat.value = ''
  singleSpecies.value = ''
  singlePetName.value = ''
  bulkText.value = ''
  bulkPreview.value = null
}

async function addSingle() {
  if (!singleName.value.trim()) {
    toast.push('请填写姓名。', 'error')
    return
  }
  adding.value = true
  try {
    const created = await api.post<{ student: Student }>(`/api/classes/${classId.value}/students`, {
      name: singleName.value.trim(),
      student_no: singleNo.value.trim() || null,
      seat_no: singleSeat.value === '' ? null : Number(singleSeat.value),
      species: singleSpecies.value || null,
      pet_name: singlePetName.value.trim() || null,
    })
    toast.push('学生已加入，新伙伴走进花园啦。', 'success')
    addOpen.value = false
    await refresh()
    roster.setReaction(created.student.id, 'walk')
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '添加失败。', 'error')
  } finally {
    adding.value = false
  }
}

async function previewBulk() {
  if (!bulkText.value.trim()) {
    toast.push('请粘贴学生名单。', 'error')
    return
  }
  adding.value = true
  try {
    bulkPreview.value = await api.post<BulkResult>(
      `/api/classes/${classId.value}/students/bulk`,
      { text: bulkText.value, preview: true },
    )
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '解析失败。', 'error')
  } finally {
    adding.value = false
  }
}

async function commitBulk() {
  adding.value = true
  try {
    const res = await api.post<BulkResult>(`/api/classes/${classId.value}/students/bulk`, {
      text: bulkText.value,
      preview: false,
    })
    toast.push(`已新增 ${res.created.length} 名学生。`, 'success')
    addOpen.value = false
    await refresh()
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '导入失败。', 'error')
  } finally {
    adding.value = false
  }
}

function previewLineLabel(item: BulkPreviewItem): string {
  return item.text ?? item.name ?? ''
}

const NORMAL_SPECIES = [
  { id: '', label: '随机' },
  { id: 'cat', label: '小猫' },
  { id: 'dog', label: '小狗' },
  { id: 'rabbit', label: '小兔' },
  { id: 'panda', label: '熊猫' },
  { id: 'fox', label: '小狐' },
]
</script>

<template>
  <div class="class-view">
    <header class="workbench-bar">
      <button type="button" class="btn btn-small" @click="router.push('/')">← 返回</button>
      <div class="workbench-title">
        <h1>{{ classInfo?.name ?? '班级' }}</h1>
        <span class="workbench-count">{{ students.length }} 名学生</span>
      </div>
      <input
        v-model="search" class="input workbench-search" type="search"
        placeholder="搜索姓名 / 学号" aria-label="搜索学生"
      />
      <select v-model="sort" class="select workbench-sort" aria-label="排序方式">
        <option value="seat">按座位</option>
        <option value="name">按姓名</option>
      </select>
      <button type="button" class="btn btn-small" :disabled="archived" @click="rollcallOpen = true">随机点名</button>
      <button
        type="button" class="btn btn-small" :class="{ 'btn-primary': viewMode === 'groups' }"
        @click="viewMode = viewMode === 'groups' ? 'grid' : 'groups'"
      >小组栖息地</button>
      <button
        type="button" class="btn btn-small" :class="{ 'btn-primary': viewMode === 'seat' }"
        @click="viewMode = viewMode === 'seat' ? 'grid' : 'seat'"
      >座位图</button>
      <button type="button" class="btn btn-small" :disabled="archived" @click="groupMgrOpen = true">分组</button>
      <button type="button" class="btn btn-small" @click="router.push(`/ritual/${classId}`)">周五仪式</button>
      <button type="button" class="btn btn-small" @click="router.push(`/reports/${classId}`)">周报</button>
      <button type="button" class="btn btn-small" :disabled="archived" @click="batchPraise('class')">全班表扬</button>
      <button
        type="button" class="btn btn-small"
        @click="router.push(`/display/${classId}`)"
      >
        大屏展示
      </button>
      <button type="button" class="btn btn-primary btn-small" :disabled="archived" @click="openAdd">添加学生</button>
      <ExitButton />
    </header>

    <p v-if="archived" class="archived-banner">📦 这个班级已归档，只读查看；新学期请在周报页开新班。</p>

    <div v-if="ecology && !ecology.weekly_event.disabled" class="event-banner">
      <span class="event-icon">{{ ecology.weekly_event.icon }}</span>
      <div class="event-main">
        <strong>本周事件 · {{ ecology.weekly_event.name }}</strong>
        <span>{{ ecology.weekly_event.goal_text }}</span>
        <div class="event-progress">
          <div
            class="event-progress-fill"
            :style="{ width: `${Math.round(ecology.weekly_event.progress_ratio * 100)}%` }"
          />
        </div>
      </div>
      <span v-if="ecology.weekly_event.completed" class="event-done">已完成 🎉</span>
      <span v-else class="event-remaining">还差 {{ ecology.weekly_event.remaining }}</span>
      <button
        v-if="!archived && ecology.weekly_event.swaps_left > 0" type="button"
        class="btn btn-small" @click="swapEvent"
      >换一个（剩 {{ ecology.weekly_event.swaps_left }} 次）</button>
      <button v-if="!archived" type="button" class="btn btn-small" @click="toggleEventDisabled">本周关闭</button>
    </div>
    <div v-else-if="ecology?.weekly_event.disabled" class="event-banner muted">
      <span>本周事件已关闭</span>
      <button v-if="!archived" type="button" class="btn btn-small" @click="toggleEventDisabled">重新开启</button>
    </div>

    <div v-if="fairness.length && !archived" class="fairness-bar" aria-label="教师提醒">
      <span class="fairness-title">💡 教师提醒</span>
      <span v-for="item in fairness" :key="item.key" class="fairness-item">
        {{ item.text }}
        <button type="button" class="fairness-dismiss" aria-label="本周不再提醒" @click="dismissFairness(item)">✕</button>
      </span>
    </div>

    <div v-if="loading" class="workbench-grid" aria-hidden="true">
      <div v-for="i in 8" :key="i" class="skeleton-card card" />
    </div>

    <div v-else-if="loadError" class="workbench-error">
      <p>{{ loadError }}</p>
      <button type="button" class="btn btn-primary" @click="refresh">重试</button>
    </div>

    <EmptyState
      v-else-if="students.length === 0 && !search"
      title="这个班级还没有学生"
      hint="先请第一位小伙伴进来吧。"
      action-label="添加学生"
      @action="openAdd"
    />

    <EmptyState
      v-else-if="students.length === 0"
      title="没有找到匹配的学生"
      hint="换个关键词试试。"
    />

    <SeatMap
      v-else-if="viewMode === 'seat'"
      :class-id="classId" :students="students" :editable="!archived"
      @changed="refresh" @open="openDrawer"
    />

    <div v-else-if="viewMode === 'groups'" class="groups-view">
      <GardenScene v-if="ecology" :elements="ecology.garden_elements" compact class="groups-garden" />
      <div v-if="!ecology?.groups.length" class="groups-empty">
        <p>还没有小组。点「分组」自动分一组，栖息地就会出现啦。</p>
        <button type="button" class="btn btn-primary" :disabled="archived" @click="groupMgrOpen = true">去分组</button>
      </div>
      <section
        v-for="g in ecology?.groups ?? []" :key="g.id" class="habitat"
        :style="{ borderTopColor: g.color }"
      >
        <header class="habitat-head">
          <h2>{{ g.name }}</h2>
          <span class="habitat-stage">{{ g.stage_name }}{{ g.reached ? ' · 已达标 ⭐' : '' }}</span>
          <div class="habitat-progress">
            <div class="habitat-progress-fill" :style="{ width: `${Math.round(g.stage_progress * 100)}%` }" />
          </div>
          <button
            type="button" class="btn btn-small" :disabled="archived"
            @click="batchPraise('group', g.id)"
          >小组表扬</button>
        </header>
        <div class="habitat-grid">
          <StudentCard
            v-for="s in students.filter((st) => st.group_id === g.id)" :key="s.id"
            :student="s" :reaction="roster.reactions[s.id] ?? null"
            :disabled="scoring.isPending(s.id) || archived" :pet-size="84" compact
            @reason="(direction) => onReason(s, direction)"
            @open="openDrawer(s)" @toggle-present="togglePresent(s)"
          />
        </div>
      </section>
      <section v-if="students.some((st) => !st.group_id)" class="habitat">
        <header class="habitat-head"><h2>未分组</h2></header>
        <div class="habitat-grid">
          <StudentCard
            v-for="s in students.filter((st) => !st.group_id)" :key="s.id"
            :student="s" :reaction="roster.reactions[s.id] ?? null"
            :disabled="scoring.isPending(s.id) || archived" :pet-size="84" compact
            @reason="(direction) => onReason(s, direction)"
            @open="openDrawer(s)" @toggle-present="togglePresent(s)"
          />
        </div>
      </section>
    </div>

    <div
      v-else
      ref="gridEl"
      class="workbench-grid"
      :style="{
        gridTemplateColumns: `repeat(${fit.cols}, 1fr)`,
        gridTemplateRows: `repeat(${fit.rows}, 1fr)`,
      }"
    >
      <StudentCard
        v-for="s in students"
        :key="s.id"
        :student="s"
        :reaction="roster.reactions[s.id] ?? null"
        :disabled="scoring.isPending(s.id)"
        :pet-size="fit.petSize"
        :compact="students.length > 18"
        @reason="(direction) => onReason(s, direction)"
        @open="openDrawer(s)"
        @toggle-present="togglePresent(s)"
      />
    </div>

    <Transition name="snackbar">
      <div v-if="scoring.lastAction.value" class="undo-bar" role="status">
        <span>
          {{ scoring.lastAction.value.studentName }}
          {{ formatDelta(scoring.lastAction.value.delta) }}
        </span>
        <button type="button" class="btn btn-small" @click="scoring.undo()">撤销</button>
      </div>
    </Transition>

    <Teleport to="body">
      <div v-if="addOpen" class="dialog-mask" @click.self="addOpen = false">
        <div class="dialog" role="dialog" aria-modal="true" aria-label="添加学生">
          <h2>添加学生</h2>
          <div class="add-tabs">
            <button
              type="button" class="add-tab" :class="{ active: addTab === 'single' }"
              @click="addTab = 'single'"
            >
              单个添加
            </button>
            <button
              type="button" class="add-tab" :class="{ active: addTab === 'bulk' }"
              @click="addTab = 'bulk'"
            >
              批量导入
            </button>
          </div>

          <template v-if="addTab === 'single'">
            <div class="field">
              <label for="stu-name">姓名</label>
              <input id="stu-name" v-model="singleName" class="input" maxlength="20" />
            </div>
            <div class="field">
              <label for="stu-no">学号（可选）</label>
              <input id="stu-no" v-model="singleNo" class="input" maxlength="20" />
            </div>
            <div class="field">
              <label for="stu-seat">座位号（可选）</label>
              <input id="stu-seat" v-model="singleSeat" class="input" type="number" min="1" max="99" />
            </div>
            <div class="field">
              <label for="stu-pet-name">宠物名字（可选，学生自己起）</label>
              <input id="stu-pet-name" v-model="singlePetName" class="input" maxlength="20" placeholder="例如：跳跳" />
            </div>
            <div class="field">
              <label for="stu-species">宠物（可选）</label>
              <select id="stu-species" v-model="singleSpecies" class="select">
                <option v-for="sp in NORMAL_SPECIES" :key="sp.id" :value="sp.id">
                  {{ sp.label }}
                </option>
              </select>
            </div>
            <div class="dialog-actions">
              <button type="button" class="btn" @click="addOpen = false">取消</button>
              <button type="button" class="btn btn-primary" :disabled="adding" @click="addSingle">
                添加
              </button>
            </div>
          </template>

          <template v-else>
            <div class="field">
              <label for="bulk-text">每行一个学生：姓名、姓名,学号 或 姓名[TAB]学号[TAB]座位号</label>
              <textarea
                id="bulk-text" v-model="bulkText" class="textarea"
                placeholder="林小满,03&#10;陈一诺,04&#10;王梓涵	05	5"
              />
            </div>
            <div v-if="bulkPreview" class="bulk-preview">
              <p>将新增 {{ bulkPreview.created.length }} 人，跳过 {{ bulkPreview.skipped.length }} 行，错误 {{ bulkPreview.errors.length }} 行。</p>
              <ul v-if="bulkPreview.skipped.length">
                <li v-for="item in bulkPreview.skipped" :key="'s' + item.line">
                  第 {{ item.line }} 行跳过（{{ item.reason }}）：{{ previewLineLabel(item) }}
                </li>
              </ul>
              <ul v-if="bulkPreview.errors.length" class="bulk-errors">
                <li v-for="item in bulkPreview.errors" :key="'e' + item.line">
                  第 {{ item.line }} 行错误（{{ item.reason }}）：{{ previewLineLabel(item) }}
                </li>
              </ul>
            </div>
            <div class="dialog-actions">
              <button type="button" class="btn" @click="addOpen = false">取消</button>
              <button v-if="!bulkPreview" type="button" class="btn" :disabled="adding" @click="previewBulk">
                预览
              </button>
              <button
                v-else type="button" class="btn btn-primary"
                :disabled="adding || bulkPreview.created.length === 0"
                @click="commitBulk"
              >
                确认导入 {{ bulkPreview.created.length }} 人
              </button>
            </div>
          </template>
        </div>
      </div>
    </Teleport>

    <ReasonSheet
      :open="reasonState !== null"
      :direction="reasonState?.direction ?? 1"
      :student-name="reasonState?.student.name ?? ''"
      @pick="onReasonPick"
      @cancel="reasonState = null"
    />

    <StudentDrawer
      :open="drawerOpen"
      :student-id="drawerStudentId"
      @close="drawerOpen = false"
      @deleted="refresh"
      @updated="refresh"
    />

    <Transition name="snackbar">
      <div v-if="batchUndoIds.length" class="undo-bar batch-bar" role="status">
        <span>整批表扬已送出</span>
        <button type="button" class="btn btn-small" @click="undoBatch">撤销整批</button>
        <button type="button" class="btn btn-small" @click="batchUndoIds = []">知道了</button>
      </div>
    </Transition>

    <GroupManager
      :open="groupMgrOpen" :class-id="classId" :students="students" :ecology="ecology"
      @close="groupMgrOpen = false"
      @changed="refresh(); fetchEcology()"
    />

    <CelebrationOverlay
      :open="celebration !== null"
      :title="celebration?.title ?? ''" :subtitle="celebration?.subtitle"
      :pets="students.map((s) => ({ species: s.species, level: s.level as 1|2|3|4|5, seed: s.id, name: s.name }))"
      @close="celebration = null"
    />

    <RollcallOverlay
      :open="rollcallOpen"
      :class-id="classId"
      :class-name="classInfo?.name ?? ''"
      :motion-pref="motionPref"
      @close="rollcallOpen = false" @praised="fetchEcology"
    />
  </div>
</template>

<style scoped>
.class-view {
  display: flex;
  flex-direction: column;
  height: 100dvh;
  padding: 16px 24px 20px;
  overflow: hidden;
}

.workbench-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 18px;
}

.workbench-title {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-right: auto;
}

.workbench-title h1 {
  font-family: var(--font-display);
  font-size: 24px;
}

.workbench-count {
  color: var(--ink-faint);
  font-size: 13px;
}

.workbench-search {
  width: 200px;
}

.workbench-sort {
  width: 110px;
}

.workbench-grid {
  display: grid;
  flex: 1;
  min-height: 0;
  gap: 10px;
}

.skeleton-card {
  height: 280px;
  background: var(--surface-sunken);
  animation: skeleton 1.2s ease-in-out infinite;
}

@keyframes skeleton {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.55; }
}

@media (prefers-reduced-motion: reduce) {
  .skeleton-card { animation: none; }
}

:root[data-motion='reduced'] .skeleton-card {
  animation: none;
}

.workbench-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 60px 0;
  color: var(--ink-soft);
}

.undo-bar {
  position: fixed;
  bottom: 24px;
  left: 50%;
  z-index: 70;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 10px 10px 18px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--ink);
  color: var(--paper);
  transform: translateX(-50%);
  box-shadow: var(--shadow-pop);
}

.undo-bar .btn {
  min-height: 52px;
}

.snackbar-enter-active,
.snackbar-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.snackbar-enter-from,
.snackbar-leave-to {
  opacity: 0;
  transform: translate(-50%, 8px);
}

.add-tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 16px;
  padding: 4px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-sunken);
}

.add-tab {
  flex: 1;
  min-height: 52px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--ink-soft);
  font-weight: 600;
}

.add-tab.active {
  background: var(--surface);
  color: var(--moss-deep);
}

.bulk-preview {
  max-height: 180px;
  overflow-y: auto;
  padding: 10px 12px;
  border: 1px dashed var(--line);
  border-radius: var(--radius-sm);
  font-size: 13px;
}

.bulk-preview ul {
  margin: 6px 0 0;
  padding-left: 18px;
}

.bulk-errors li {
  color: var(--danger);
}


.archived-banner {
  margin: 0 0 10px; padding: 10px 16px; border-radius: var(--radius-sm);
  background: var(--surface-sunken); color: var(--ink-soft); font-weight: 600;
}
.event-banner {
  display: flex; align-items: center; gap: 14px; margin-bottom: 10px;
  padding: 10px 16px; border: 1px solid var(--line); border-radius: var(--radius-sm);
  background: var(--surface);
}
.event-banner.muted { color: var(--ink-faint); }
.event-icon { font-size: 30px; }
.event-main { display: flex; flex: 1; flex-direction: column; gap: 2px; min-width: 0; }
.event-main span { color: var(--ink-soft); font-size: 13px; }
.event-progress { height: 10px; border-radius: 5px; background: var(--surface-sunken); overflow: hidden; }
.event-progress-fill { height: 100%; border-radius: 5px; background: var(--moss-deep); transition: width .5s ease; }
.event-remaining, .event-done { font-weight: 700; white-space: nowrap; }
.fairness-bar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 10px;
  padding: 8px 14px; border: 1px dashed var(--line); border-radius: var(--radius-sm);
  background: var(--surface-sunken); font-size: 13px;
}
.fairness-title { font-weight: 700; }
.fairness-item {
  display: inline-flex; align-items: center; gap: 6px; padding: 4px 6px 4px 12px;
  border-radius: var(--radius-pill); background: var(--surface);
}
.fairness-dismiss {
  width: 36px; height: 36px; border: 0; border-radius: 50%;
  background: var(--surface-sunken); color: var(--ink-soft);
}
.groups-view { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; padding-bottom: 8px; }
.groups-garden { max-height: 180px; }
.groups-empty { text-align: center; padding: 40px 0; color: var(--ink-soft); }
.habitat {
  border: 1px solid var(--line); border-top: 6px solid var(--line);
  border-radius: var(--radius-sm); background: var(--surface); padding: 12px 16px;
}
.habitat-head { display: flex; align-items: center; gap: 14px; margin-bottom: 10px; }
.habitat-head h2 { margin: 0; font-size: 18px; }
.habitat-stage { color: var(--moss-deep); font-weight: 700; white-space: nowrap; }
.habitat-progress { flex: 1; height: 10px; border-radius: 5px; background: var(--surface-sunken); overflow: hidden; }
.habitat-progress-fill { height: 100%; background: var(--moss-deep); transition: width .5s ease; }
.habitat-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; }
.batch-bar { bottom: 88px; }

@media (max-width: 599px) {
  .workbench-search {
    width: 100%;
  }
}
</style>