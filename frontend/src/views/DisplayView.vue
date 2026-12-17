<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '../api/client'
import type { DisplayData, SettingsData, Student } from '../api/types'
import AppIcon from '../components/AppIcon.vue'
import CelebrationOverlay from '../components/CelebrationOverlay.vue'
import ExitButton from '../components/ExitButton.vue'
import GardenScene from '../components/GardenScene.vue'
import SeatMap from '../components/SeatMap.vue'
import WanderPet from '../components/WanderPet.vue'
import PetSprite from '../components/pets/PetSprite.vue'
import type { PetLevel, PetReaction } from '../components/pets/types'
import { usePolling } from '../composables/usePolling'
import { useReducedMotion } from '../composables/useReducedMotion'
import { classColorHex } from '../utils/constants'
import { computeFitGrid } from '../utils/fitGrid'

const route = useRoute()
const router = useRouter()
const { applyPreference } = useReducedMotion()

const classId = computed(() => Number(route.params.id))
const data = ref<DisplayData | null>(null)
const reactions = ref<Record<number, PetReaction>>({})
const topbarVisible = ref(true)
const layout = ref<'grid' | 'groups' | 'seat'>('grid')
const celebration = ref(false)
let prevCompleted: boolean | null = null

let nonce = 0
let hideTimer: number | undefined
const prevLevels = new Map<number, number>()

// 大屏固定座位序：无按分排序、无数值展示（双轨硬规则）
const students = computed(() => data.value?.students ?? [])

const gridEl = ref<HTMLElement | null>(null)
const gridSize = ref({ width: 1880, height: 940 })
let gridObserver: ResizeObserver | undefined
const fit = computed(() =>
  computeFitGrid(students.value.length, gridSize.value.width, gridSize.value.height, 10, 72),
)
const petSize = computed(() => fit.value.petSize)

async function fetchDisplay() {
  const res = await api.get<DisplayData>(`/api/classes/${classId.value}/display`)
  // 检测升级并触发 evolve
  for (const s of res.students) {
    const prev = prevLevels.get(s.id)
    if (prev !== undefined && s.level > prev) {
      nonce += 1
      reactions.value[s.id] = { type: 'levelup', nonce }
    }
    prevLevels.set(s.id, s.level)
  }
  if (prevCompleted === false && res.weekly_event?.completed) celebration.value = true
  prevCompleted = res.weekly_event?.completed ?? null
  data.value = res
}

const { failed } = usePolling(fetchDisplay, 3000)

function onMouseMove() {
  topbarVisible.value = true
  window.clearTimeout(hideTimer)
  hideTimer = window.setTimeout(() => {
    topbarVisible.value = false
  }, 3000)
}

onMounted(() => {
  window.addEventListener('mousemove', onMouseMove)
  window.addEventListener('touchstart', onMouseMove, { passive: true })
  onMouseMove()
  if (gridEl.value && typeof ResizeObserver !== 'undefined') {
    gridObserver = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect
      if (rect) gridSize.value = { width: rect.width, height: rect.height }
    })
    gridObserver.observe(gridEl.value)
  }
  void api
    .get<SettingsData>('/api/settings')
    .then((s) => applyPreference(s.motion_pref))
    .catch(() => undefined)
})

onBeforeUnmount(() => {
  window.removeEventListener('mousemove', onMouseMove)
  window.removeEventListener('touchstart', onMouseMove)
  window.clearTimeout(hideTimer)
  gridObserver?.disconnect()
})

function exit() {
  void router.push(`/class/${classId.value}`)
}

function reactionOf(s: Student): PetReaction | null {
  return reactions.value[s.id] ?? null
}

</script>

<template>
  <div class="display-page" @mousemove.passive="onMouseMove">
    <header class="display-topbar" :class="{ hidden: !topbarVisible }">
      <span class="display-class-name">{{ data?.class.name ?? '' }}</span>
      <span class="display-count">{{ students.length }} 名学生</span>
      <div class="display-controls">
        <button type="button" class="btn btn-small" :class="{ 'btn-primary': layout === 'grid' }" @click="layout = 'grid'">全班</button>
        <button v-if="data?.groups.length" type="button" class="btn btn-small" :class="{ 'btn-primary': layout === 'groups' }" @click="layout = 'groups'">小组栖息地</button>
        <button v-if="students.some((s) => s.seat_row)" type="button" class="btn btn-small" :class="{ 'btn-primary': layout === 'seat' }" @click="layout = 'seat'">座位图</button>
        <button type="button" class="btn btn-small" @click="exit">返回课堂</button>
        <ExitButton />
      </div>
    </header>

    <div v-if="failed" class="display-offline" role="status">连接中断，正在重试…</div>

    <div v-if="data && !data.weekly_event.disabled" class="display-event">
      <span class="display-event-icon" aria-hidden="true">{{ data.weekly_event.icon }}</span>
      <strong class="display-event-name">本周事件 · {{ data.weekly_event.name }}</strong>
      <div class="display-event-progress">
        <div class="display-event-fill" :style="{ width: `${Math.round(data.weekly_event.progress_ratio * 100)}%` }" />
      </div>
      <span class="display-event-status" :class="{ done: data.weekly_event.completed }">
        {{ data.weekly_event.completed ? '完成啦' : `还差 ${data.weekly_event.remaining}` }}
      </span>
    </div>

    <GardenScene v-if="data?.garden_elements.length" :elements="data.garden_elements" compact class="display-garden" />

    <div v-if="data?.honor_pets.length" class="honor-zone">
      <span class="honor-title">
        <AppIcon name="trophy" :size="18" />
        荣誉区
      </span>
      <span v-for="pet in data.honor_pets" :key="pet.id" class="honor-pet">
        <PetSprite :species="(pet.species as Student['species'])" :level="5" :seed="pet.id" :size="48" quality="smooth" decorative />
        {{ pet.student_name }}的{{ pet.pet_name || '伙伴' }}
      </span>
    </div>

    <div v-if="layout === 'seat' && data" class="display-seat">
      <SeatMap :class-id="classId" :students="students" :editable="false" />
    </div>

    <main v-else-if="layout === 'groups' && data" class="display-groups">
      <section v-for="g in data.groups" :key="g.id" class="display-habitat" :style="{ '--group-color': classColorHex(g.color) }">
        <header>
          <span class="group-dot" aria-hidden="true" />
          <h2>{{ g.name }}</h2>
          <span>{{ g.stage_name }}{{ g.reached ? ' · 已达标' : '' }}</span>
          <div class="display-event-progress">
            <div class="display-event-fill" :style="{ width: `${Math.round(g.stage_progress * 100)}%` }" />
          </div>
        </header>
        <div class="habitat-pets">
          <div v-for="s in students.filter((st) => st.group_id === g.id)" :key="s.id" class="display-cell">
            <WanderPet
              :species="s.species" :level="s.level as PetLevel" :seed="s.id"
              :state="s.is_present ? 'idle' : 'sleepy'" :reaction="reactionOf(s)"
              :size="96" quality="balanced" decorative
            />
            <p class="display-name small">{{ s.name }}</p>
            <div class="display-meta">
              <span class="display-pet-name">{{ s.pet_name || s.species_name }}</span>
              <span class="display-stage">L{{ s.level }} · {{ s.stage }}</span>
            </div>
          </div>
        </div>
      </section>
      <section v-if="students.some((st) => !st.group_id)" class="display-habitat">
        <header><h2>未分组</h2></header>
        <div class="habitat-pets">
          <div v-for="s in students.filter((st) => !st.group_id)" :key="s.id" class="display-cell">
            <WanderPet
              :species="s.species" :level="s.level as PetLevel" :seed="s.id"
              :state="s.is_present ? 'idle' : 'sleepy'" :reaction="reactionOf(s)"
              :size="96" quality="balanced" decorative
            />
            <p class="display-name small">{{ s.name }}</p>
          </div>
        </div>
      </section>
    </main>

    <main
      v-else
      ref="gridEl"
      class="display-grid"
      :style="{
        '--pet-size': `${petSize}px`,
        gridTemplateColumns: `repeat(${fit.cols}, 1fr)`,
        gridTemplateRows: `repeat(${fit.rows}, 1fr)`,
      }"
    >
      <div v-for="s in students" :key="s.id" class="display-cell">
        <PetSprite
          :species="s.species"
          :level="s.level as PetLevel"
          :state="s.pet_state"
          :reaction="reactionOf(s)"
          :seed="s.id"
          :size="petSize"
          quality="balanced"
          decorative
        />
        <p class="display-name">{{ s.name }}</p>
        <div class="display-meta">
          <span class="display-pet-name">{{ s.pet_name || s.species_name }}</span>
          <span class="display-stage">L{{ s.level }} · {{ s.stage }}</span>
        </div>
      </div>
    </main>

    <CelebrationOverlay
      :open="celebration"
      :title="`本周事件完成：${data?.weekly_event.name ?? ''}`"
      subtitle="花园里长出了新伙伴！"
      :pets="students.map((s) => ({ species: s.species, level: s.level as PetLevel, seed: s.id, name: s.name }))"
      @close="celebration = false"
    />
  </div>
</template>

<style scoped>
.display-page {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100dvh;
  overflow: hidden;
  background-color: oklch(0.97 0.018 165);
  background-image:
    radial-gradient(1100px 520px at 50% -12%, oklch(0.95 0.045 200 / 0.75), transparent 65%),
    radial-gradient(900px 420px at 100% 100%, oklch(0.93 0.05 145 / 0.55), transparent 65%),
    radial-gradient(800px 380px at 0% 95%, oklch(0.94 0.045 130 / 0.45), transparent 65%);
}

.display-topbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: var(--z-sticky);
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 20px;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
  box-shadow: 0 4px 16px oklch(0.3 0.03 160 / 0.08);
  transition: opacity 0.25s var(--ease-out), transform 0.25s var(--ease-out);
}

.display-topbar.hidden {
  opacity: 0;
  pointer-events: none;
  transform: translateY(-100%);
}

.display-class-name {
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.display-count {
  color: var(--ink-soft);
  font-size: 14px;
}

.display-controls {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 8px;
}

.display-offline {
  position: fixed;
  top: 62px;
  left: 50%;
  z-index: 30;
  padding: 7px 16px;
  border-radius: var(--radius-pill);
  background: var(--ink);
  color: var(--surface);
  font-size: 13px;
  transform: translateX(-50%);
}

.display-event {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
  margin: 12px 20px 0;
  padding: 8px 16px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: color-mix(in oklch, var(--surface) 88%, transparent);
  box-shadow: 0 1px 2px oklch(0.3 0.03 160 / 0.04);
  font-size: 18px;
}

.display-event-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: var(--sun-soft);
  font-size: 19px;
}

.display-event-name {
  font-weight: 800;
  white-space: nowrap;
}

.display-event-progress {
  flex: 1;
  height: 12px;
  border-radius: var(--radius-pill);
  background: var(--surface-sunken);
  overflow: hidden;
}

.display-event-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--moss), oklch(0.63 0.15 140));
  transition: width 0.5s var(--ease-out);
}

.display-event-status {
  padding: 3px 12px;
  border-radius: var(--radius-pill);
  background: var(--sun-soft);
  color: oklch(0.42 0.08 70);
  font-size: 15px;
  font-weight: 800;
  white-space: nowrap;
}

.display-event-status.done {
  background: var(--moss-soft);
  color: var(--moss-deep);
}

.display-garden {
  max-height: 132px;
  flex-shrink: 0;
  margin: 2px 20px 0;
}

.honor-zone {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 10px;
  flex-shrink: 0;
  padding: 6px 20px 2px;
  font-weight: 700;
}

.honor-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 11px;
  border-radius: var(--radius-pill);
  background: var(--sun-soft);
  color: oklch(0.42 0.08 70);
  font-size: 14px;
  font-weight: 800;
}

.honor-pet {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 12px 2px 4px;
  border: 1px solid var(--line);
  border-radius: var(--radius-pill);
  background: var(--surface);
  font-size: 14px;
}

.display-seat {
  flex: 1;
  min-height: 0;
  display: flex;
  padding: 8px 20px 16px;
}

.display-groups {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
  gap: 14px;
  padding: 10px 20px 20px;
}

.display-habitat {
  padding: 12px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: color-mix(in oklch, var(--surface) 90%, transparent);
}

.display-habitat header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.display-habitat .group-dot {
  width: 12px;
  height: 12px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--group-color, var(--moss));
}

.display-habitat h2 {
  margin: 0;
  font-size: 21px;
  font-weight: 800;
}

.display-habitat header > span:not(.group-dot) {
  color: var(--moss-deep);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
}

.habitat-pets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.display-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  gap: 2px;
  min-width: 0;
  min-height: 0;
  padding: 8px 6px 6px;
  border: 1px solid oklch(0.92 0.012 160);
  border-radius: 16px;
  background: color-mix(in oklch, var(--surface) 84%, transparent);
  text-align: center;
  overflow: hidden;
}

.display-grid {
  display: grid;
  flex: 1;
  min-height: 0;
  gap: 10px;
  padding: 12px 20px 16px;
}

.display-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 22px;
  font-weight: 800;
  line-height: 1.15;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.display-name.small {
  font-size: 17px;
}

.display-meta {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 2px 6px;
  max-width: 100%;
  min-width: 0;
  font-size: 12px;
  line-height: 1.25;
}

.display-pet-name {
  overflow: hidden;
  color: var(--ink-soft);
  font-weight: 600;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.display-stage {
  flex-shrink: 0;
  padding: 1px 7px;
  border-radius: var(--radius-pill);
  background: var(--moss-soft);
  color: var(--moss-deep);
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

@media (prefers-reduced-motion: reduce) {
  .display-topbar {
    transition: none;
  }
}
</style>
