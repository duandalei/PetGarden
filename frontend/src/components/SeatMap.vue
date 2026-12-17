<script setup lang="ts">
import { computed, ref } from 'vue'

import { api, ApiError } from '../api/client'
import type { Student } from '../api/types'
import WanderPet from './WanderPet.vue'
import { useToastStore } from '../stores/toast'

const props = defineProps<{
  classId: number
  students: Student[]
  editable: boolean
}>()
const emit = defineEmits<{ changed: []; open: [student: Student] }>()

const toast = useToastStore()
const selected = ref<number | null>(null)

const MAX_SEATS = 20
const rows = computed(() =>
  Math.min(MAX_SEATS, Math.max(4, ...props.students.map((s) => s.seat_row ?? 0)) + (props.editable ? 1 : 0)),
)
const cols = computed(() =>
  Math.min(MAX_SEATS, Math.max(6, ...props.students.map((s) => s.seat_col ?? 0)) + (props.editable ? 1 : 0)),
)
const cellMap = computed(() => {
  const map = new Map<string, Student>()
  for (const s of props.students) {
    if (s.seat_row && s.seat_col) map.set(`${s.seat_row}-${s.seat_col}`, s)
  }
  return map
})
const unseated = computed(() => props.students.filter((s) => !s.seat_row || !s.seat_col))

async function place(row: number, col: number) {
  if (!props.editable) return
  const occupant = cellMap.value.get(`${row}-${col}`)
  if (selected.value === null) {
    if (occupant) selected.value = occupant.id
    return
  }
  if (occupant && occupant.id !== selected.value) {
    toast.push('这个座位已经有人啦。', 'error')
    return
  }
  const sid = selected.value
  selected.value = null
  try {
    await api.patch(`/api/students/${sid}`, { seat_row: row, seat_col: col })
    emit('changed')
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  }
}

async function clearSeat() {
  if (selected.value === null) return
  const sid = selected.value
  selected.value = null
  try {
    await api.patch(`/api/students/${sid}`, { seat_row: 0, seat_col: 0 })
    emit('changed')
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '操作失败。', 'error')
  }
}
</script>

<template>
  <div class="seat-map-wrap">
    <p v-if="editable" class="hint">
      点选一位学生，再点座位格放下；点已入座学生可挪座。
      <button v-if="selected !== null" type="button" class="btn btn-small" @click="clearSeat">
        移出座位图
      </button>
    </p>
    <div v-if="editable && unseated.length" class="unseated">
      <span>未入座：</span>
      <button
        v-for="s in unseated" :key="s.id" type="button" class="chip"
        :class="{ selected: selected === s.id }" @click="selected = s.id"
      >
        {{ s.name }}
      </button>
    </div>
    <div
      class="seat-grid"
      :style="{ gridTemplateColumns: `repeat(${cols}, 1fr)`, gridTemplateRows: `repeat(${rows}, 1fr)` }"
    >
      <template v-for="row in rows" :key="row">
        <button
          v-for="col in cols" :key="`${row}-${col}`" type="button" class="seat-cell"
          :class="{ occupied: cellMap.has(`${row}-${col}`), target: editable && selected !== null }"
          @click="editable ? place(row, col) : cellMap.get(`${row}-${col}`) && emit('open', cellMap.get(`${row}-${col}`)!)"
        >
          <template v-if="cellMap.get(`${row}-${col}`)">
            <WanderPet
              :species="cellMap.get(`${row}-${col}`)!.species"
              :level="(cellMap.get(`${row}-${col}`)!.level as 1 | 2 | 3 | 4 | 5)"
              :seed="cellMap.get(`${row}-${col}`)!.id"
              :state="cellMap.get(`${row}-${col}`)!.is_present ? 'idle' : 'sleepy'"
              :size="64" quality="balanced" decorative
            />
            <span class="seat-name">{{ cellMap.get(`${row}-${col}`)!.name }}</span>
          </template>
          <span v-else class="seat-empty">{{ row }}-{{ col }}</span>
        </button>
      </template>
    </div>
    <p class="podium">讲 台</p>
  </div>
</template>

<style scoped>
.seat-map-wrap {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
  gap: 8px;
}
.hint {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0;
  color: var(--ink-soft);
  font-size: 13px;
}
.unseated {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  max-height: 64px;
  overflow-y: auto;
}
.chip {
  min-height: 44px;
  padding: 6px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--surface);
}
.chip.selected {
  background: var(--moss-deep);
  color: #fff;
  font-weight: 700;
}
.seat-grid {
  display: grid;
  flex: 1;
  min-height: 0;
  gap: 8px;
}
.seat-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-height: 72px;
  border: 1px dashed var(--line-strong);
  border-radius: 12px;
  background: var(--surface-sunken);
  transition: border-color 0.15s var(--ease-out), background-color 0.15s var(--ease-out);
}
.seat-cell.occupied {
  border-style: solid;
  border-color: var(--line);
  background: var(--surface);
}
.seat-cell.target {
  border-color: var(--moss);
  background: var(--moss-soft);
}
.seat-name {
  font-weight: 700;
  font-size: 14px;
}
.seat-empty {
  color: var(--ink-faint);
  font-size: 12px;
}
.podium {
  margin: 0;
  padding: 9px;
  border-radius: 12px;
  background: var(--surface);
  border: 1px solid var(--line);
  text-align: center;
  letter-spacing: 1em;
  color: var(--ink-soft);
  font-size: 13px;
  font-weight: 700;
}
</style>
