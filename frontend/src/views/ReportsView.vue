<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, ApiError } from '../api/client'
import type { ClassSummary, ParentSheet, Student, WeeklyReport } from '../api/types'
import ExitButton from '../components/ExitButton.vue'
import GardenScene from '../components/GardenScene.vue'
import PetSprite from '../components/pets/PetSprite.vue'
import type { PetLevel } from '../components/pets/types'
import { useToastStore } from '../stores/toast'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()
const classId = computed(() => Number(route.params.id))

const report = ref<WeeklyReport | null>(null)
const students = ref<Student[]>([])
const sheet = ref<ParentSheet | null>(null)
const sheetStudentId = ref<number | null>(null)
const newTermName = ref('')
const carry = ref(true)
const busy = ref(false)
const error = ref('')

const archived = computed(() => report.value?.class.archived ?? false)
const maxCurve = computed(() =>
  Math.max(1, ...(sheet.value?.weekly_curve.map((w) => w.count) ?? [1])),
)

onMounted(load)

async function load() {
  try {
    report.value = await api.get<WeeklyReport>(`/api/classes/${classId.value}/weekly-report`)
    const res = await api.get<{ students: Student[] }>(`/api/classes/${classId.value}/students`)
    students.value = res.students
    if (res.students.length && sheetStudentId.value === null) {
      sheetStudentId.value = res.students[0].id
    }
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载失败。'
  }
}

async function makeSheet() {
  if (sheetStudentId.value === null) return
  busy.value = true
  try {
    sheet.value = await api.get<ParentSheet>(`/api/students/${sheetStudentId.value}/parent-sheet`)
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '生成失败。', 'error')
  } finally {
    busy.value = false
  }
}

function printSheet() {
  window.print()
}

async function exportCsv() {
  busy.value = true
  try {
    const res = await api.post<{ files: string[]; folder: string }>(
      `/api/classes/${classId.value}/export-csv`,
    )
    toast.push(`已导出到 ${res.folder}：${res.files.join('、')}`, 'success', 6000)
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '导出失败。', 'error')
  } finally {
    busy.value = false
  }
}

async function archiveToggle() {
  busy.value = true
  try {
    await api.post(`/api/classes/${classId.value}/${archived.value ? 'unarchive' : 'archive'}`)
    toast.push(archived.value ? '已取消归档。' : '已归档，旧班只读保留。', 'success')
    await load()
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  } finally {
    busy.value = false
  }
}

async function newTerm() {
  if (!newTermName.value.trim()) {
    toast.push('请填写新班级名称。', 'error')
    return
  }
  busy.value = true
  try {
    const res = await api.post<{ class: ClassSummary; copied_students: number }>(
      `/api/classes/${classId.value}/new-term`,
      { name: newTermName.value.trim(), carry_students: carry.value, archive_old: true },
    )
    toast.push(`新班已开张，沿用 ${res.copied_students} 名学生；旧班已归档。`, 'success', 6000)
    router.push(`/class/${res.class.id}`)
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="reports-page">
    <header class="reports-bar no-print">
      <button type="button" class="btn btn-small" @click="router.push(`/class/${classId}`)">← 返回课堂</button>
      <h1>📊 {{ report?.class.name ?? '' }} · 周报与归档</h1>
      <span v-if="archived" class="badge">已归档（只读）</span>
      <div class="spacer" />
      <button type="button" class="btn btn-small" :disabled="busy" @click="exportCsv">导出 CSV</button>
      <ExitButton />
    </header>

    <p v-if="error" class="reports-error">{{ error }}</p>

    <main v-else-if="report" class="reports-main">
      <section class="card-block no-print">
        <h2>本周概览（{{ report.week_start }} 起）</h2>
        <div class="stat-grid">
          <div class="stat"><strong>{{ report.positive_events }}</strong><span>次表扬</span></div>
          <div class="stat"><strong>{{ report.praised_count }}/{{ report.student_count }}</strong><span>被表扬学生</span></div>
          <div class="stat"><strong>{{ Math.round(report.coverage_ratio * 100) }}%</strong><span>覆盖率</span></div>
          <div class="stat">
            <strong>{{ report.weekly_event.icon }} {{ report.weekly_event.name }}</strong>
            <span>{{ report.weekly_event.completed ? '本周事件已完成' : `还差 ${report.weekly_event.remaining}` }}</span>
          </div>
        </div>
        <p v-if="report.concentration.note" class="note">💡 {{ report.concentration.note }}</p>
        <div class="two-col">
          <div>
            <h3>表扬类别</h3>
            <p v-for="c in report.categories" :key="c.key" class="row-line">
              <span>{{ c.name }}</span><strong>{{ c.count }}</strong>
            </p>
            <p v-if="!report.categories.length" class="muted">本周还没有表扬记录。</p>
          </div>
          <div>
            <h3>常用表扬语</h3>
            <p v-for="r in report.top_reasons" :key="r.reason" class="row-line">
              <span>{{ r.reason }}</span><strong>{{ r.count }}</strong>
            </p>
            <h3>本周还没被表扬</h3>
            <p class="muted">
              {{ report.unseen.length ? report.unseen.map((s) => s.name).join('、') : '全班都被表扬啦 🎉' }}
            </p>
          </div>
        </div>
        <div v-if="report.groups.length">
          <h3>小组栖息地（教师视图）</h3>
          <p v-for="g in report.groups" :key="g.id" class="row-line">
            <span>{{ g.name }} · {{ g.stage_name }}</span>
            <strong>本学期达标 {{ g.term_stars ?? 0 }} 周 ⭐</strong>
          </p>
        </div>
        <GardenScene v-if="report.garden_elements.length" :elements="report.garden_elements" compact />
      </section>

      <section class="card-block no-print">
        <h2>家长会一页纸</h2>
        <p class="muted">无排名、无减分，只讲成长。选学生 → 生成 → 打印。</p>
        <div class="sheet-controls">
          <select v-model="sheetStudentId" class="select" aria-label="选择学生">
            <option v-for="s in students" :key="s.id" :value="s.id">{{ s.name }}</option>
          </select>
          <button type="button" class="btn btn-primary" :disabled="busy" @click="makeSheet">生成一页纸</button>
          <button v-if="sheet" type="button" class="btn" @click="printSheet">打印</button>
        </div>
      </section>

      <article v-if="sheet" class="parent-sheet">
        <header>
          <PetSprite
            :species="(sheet.pet.species as Student['species'])"
            :level="sheet.pet.level as PetLevel" :seed="sheet.student.id" :size="120" decorative
          />
          <div>
            <h2>{{ sheet.student.name }} 的成长花园</h2>
            <p>{{ sheet.class_name }} · 伙伴「{{ sheet.pet.name || sheet.pet.species_name }}」{{ sheet.pet.stage }}</p>
            <p v-if="sheet.personality_tags.length">
              {{ sheet.personality_tags.map((t) => t.tag).join(' · ') }}
            </p>
          </div>
        </header>
        <p class="sheet-total">本学期共收到 <strong>{{ sheet.total_praise }}</strong> 次表扬</p>
        <div class="two-col">
          <div>
            <h3>闪光点</h3>
            <p v-for="r in sheet.top_reasons" :key="r.reason" class="row-line">
              <span>{{ r.reason }}</span><strong>{{ r.count }} 次</strong>
            </p>
            <p v-for="c in sheet.categories" :key="c.key" class="row-line">
              <span>{{ c.name }}</span><strong>{{ c.count }}</strong>
            </p>
          </div>
          <div>
            <h3>近 8 周表扬次数</h3>
            <div class="curve">
              <div v-for="w in sheet.weekly_curve" :key="w.week_start" class="curve-col">
                <div class="curve-bar" :style="{ height: `${(w.count / maxCurve) * 72 + 4}px` }" />
                <span>{{ w.count }}</span>
              </div>
            </div>
          </div>
        </div>
        <div v-if="sheet.highlights.length">
          <h3>最近的高光时刻</h3>
          <p v-for="(h, i) in sheet.highlights" :key="i" class="row-line">
            <span>{{ h.reason }}</span><span class="muted">{{ h.created_at.slice(0, 10) }}</span>
          </p>
        </div>
        <p v-if="sheet.honors.length">
          🏆 荣誉：{{ sheet.honors.map((h) => h.title).join('、') }}
        </p>
        <p v-if="sheet.companions.length">
          🎓 已毕业伙伴：{{ sheet.companions.map((p) => p.name || p.species_name).join('、') }}
        </p>
        <footer>宠物花园 · 每一份努力都值得被看见</footer>
      </article>

      <section class="card-block no-print">
        <h2>学期归档与新学期</h2>
        <p class="muted">
          归档后旧班只读保留、数据完整可查；开新班可沿用名单，宠物与成长重新开始。
        </p>
        <div class="sheet-controls">
          <input v-model="newTermName" class="input" placeholder="新班级名称，如：四年级二班" maxlength="30" />
          <label class="carry"><input v-model="carry" type="checkbox" /> 沿用学生名单（含分组与座位）</label>
          <button type="button" class="btn btn-primary" :disabled="busy" @click="newTerm">
            开新班并归档旧班
          </button>
        </div>
        <button type="button" class="btn" :disabled="busy" @click="archiveToggle">
          {{ archived ? '取消归档（恢复可写）' : '仅归档这个班级' }}
        </button>
      </section>
    </main>
  </div>
</template>

<style scoped>
.reports-page { height: 100dvh; overflow-y: auto; padding: 16px 24px 32px; }
.reports-bar { display: flex; align-items: center; gap: 14px; margin-bottom: 16px; }
.reports-bar h1 { margin: 0; font-size: 23px; }
.spacer { flex: 1; }
.reports-main { display: flex; flex-direction: column; gap: 16px; max-width: 980px; margin: 0 auto; }
.card-block {
  padding: 20px 24px; border: 1px solid var(--line); border-radius: var(--radius-sm);
  background: var(--surface);
}
.card-block h2 { margin-top: 0; }
.stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }
.stat {
  display: flex; flex-direction: column; gap: 2px; padding: 14px;
  border-radius: var(--radius-sm); background: var(--surface-sunken);
}
.stat strong { font-size: 26px; }
.stat span, .muted { color: var(--ink-faint); }
.note { padding: 10px 14px; border-radius: var(--radius-sm); background: var(--surface-sunken); }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
.row-line { display: flex; justify-content: space-between; gap: 12px; margin: 6px 0; }
.sheet-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: 12px; }
.carry { display: inline-flex; align-items: center; gap: 8px; }
.parent-sheet {
  padding: 28px 32px; border: 2px solid var(--moss-deep); border-radius: var(--radius-sm);
  background: #fff; color: #222;
}
.parent-sheet header { display: flex; align-items: center; gap: 20px; }
.parent-sheet h2 { margin: 0 0 6px; font-size: 28px; }
.sheet-total { font-size: 19px; }
.curve { display: flex; align-items: flex-end; gap: 8px; height: 104px; }
.curve-col { display: flex; flex-direction: column; align-items: center; gap: 4px; flex: 1; }
.curve-bar { width: 100%; max-width: 34px; border-radius: 6px 6px 0 0; background: var(--moss-deep); }
.parent-sheet footer { margin-top: 18px; color: #777; text-align: center; }
.reports-error { text-align: center; color: var(--ink-soft); padding: 60px 0; }
@media print {
  .no-print { display: none !important; }
  .reports-page { height: auto; overflow: visible; padding: 0; }
  .parent-sheet { border: 0; }
}
</style>
