<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api } from '../api/client'
import type { DisplayData, SettingsData, Student } from '../api/types'
import CelebrationOverlay from '../components/CelebrationOverlay.vue'
import ExitButton from '../components/ExitButton.vue'
import GardenScene from '../components/GardenScene.vue'
import SeatMap from '../components/SeatMap.vue'
import WanderPet from '../components/WanderPet.vue'
import PetSprite from '../components/pets/PetSprite.vue'
import type { PetLevel, PetReaction } from '../components/pets/types'
import { usePolling } from '../composables/usePolling'
import { useReducedMotion } from '../composables/useReducedMotion'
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
  computeFitGrid(students.value.length, gridSize.value.width, gridSize.value.height, 8, 64),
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
      <span>{{ data.weekly_event.icon }} 本周事件 · {{ data.weekly_event.name }}</span>
      <div class="display-event-progress">
        <div class="display-event-fill" :style="{ width: `${Math.round(data.weekly_event.progress_ratio * 100)}%` }" />
      </div>
      <span>{{ data.weekly_event.completed ? '完成啦 🎉' : `还差 ${data.weekly_event.remaining}` }}</span>
    </div>

    <GardenScene v-if="data?.garden_elements.length" :elements="data.garden_elements" compact class="display-garden" />

    <div v-if="data?.honor_pets.length" class="honor-zone">
      <span class="honor-title">🏆 荣誉区</span>
      <span v-for="pet in data.honor_pets" :key="pet.id" class="honor-pet">
        <PetSprite :species="(pet.species as Student['species'])" :level="5" :seed="pet.id" :size="56" quality="smooth" decorative />
        {{ pet.student_name }}的{{ pet.pet_name || '伙伴' }}
      </span>
    </div>

    <div v-if="layout === 'seat' && data" class="display-seat">
      <SeatMap :class-id="classId" :students="students" :editable="false" />
    </div>

    <main v-else-if="layout === 'groups' && data" class="display-groups">
      <section v-for="g in data.groups" :key="g.id" class="display-habitat" :style="{ borderTopColor: g.color }">
        <header>
          <h2>{{ g.name }}</h2>
          <span>{{ g.stage_name }}{{ g.reached ? ' ⭐' : '' }}</span>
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
            <span class="badge display-stage">L{{ s.level }} · {{ s.stage }}</span>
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
        <p class="display-pet-name">{{ s.pet_name || s.species_name }}</p>
        <span class="badge display-stage">L{{ s.level }} · {{ s.stage }}</span>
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
  display: flex;
  flex-direction: column;
  height: 100dvh;
  overflow: hidden;
  background: var(--paper);
}

.display-topbar {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 10px 20px;
  border-bottom: 1px solid var(--line);
  background: rgba(250, 246, 236, 0.96);
  transition: opacity 0.3s ease, transform 0.3s ease;
}

.display-topbar.hidden {
  opacity: 0;
  pointer-events: none;
  transform: translateY(-100%);
}

.display-class-name {
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 700;
}

.display-count {
  color: var(--ink-soft);
  font-size: 14px;
}

.display-controls {
  margin-left: auto;
  display: flex;
  gap: 8px;
}

.display-offline {
  position: fixed;
  top: 54px;
  left: 50%;
  z-index: 30;
  padding: 6px 16px;
  border-radius: var(--radius-pill);
  background: var(--ink);
  color: var(--paper);
  font-size: 13px;
  transform: translateX(-50%);
}


.display-event {
  display: flex; align-items: center; gap: 16px; padding: 10px 24px 4px;
  font-size: 20px; font-weight: 700;
}
.display-event-progress {
  flex: 1; height: 14px; border-radius: 7px; background: var(--surface-sunken); overflow: hidden;
}
.display-event-fill { height: 100%; background: var(--moss-deep); transition: width .6s ease; }
.display-garden { max-height: 150px; margin: 2px 24px; }
.honor-zone {
  display: flex; flex-wrap: wrap; align-items: center; gap: 14px;
  padding: 4px 24px; font-weight: 700;
}
.honor-pet { display: inline-flex; align-items: center; gap: 6px; }
.display-seat { flex: 1; min-height: 0; display: flex; padding: 8px 24px 16px; }
.display-groups {
  flex: 1; min-height: 0; overflow-y: auto; display: grid;
  grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 14px; padding: 10px 24px 20px;
}
.display-habitat {
  border: 1px solid var(--line); border-top: 8px solid var(--line);
  border-radius: var(--radius-sm); background: var(--surface); padding: 12px 16px;
}
.display-habitat header { display: flex; align-items: center; gap: 14px; margin-bottom: 8px; }
.display-habitat h2 { margin: 0; font-size: 24px; }
.habitat-pets { display: flex; flex-wrap: wrap; gap: 6px; }
.display-name.small { font-size: 18px; }

.display-grid {
  display: grid;
  flex: 1;
  min-height: 0;
  gap: 8px;
  padding: 12px 20px 20px;
}

.display-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 8px;
}

.display-name {
  font-size: 24px;
  font-weight: 700;
}

.display-pet-name {
  font-size: 20px;
  font-weight: 600;
  color: var(--ink-soft);
  line-height: 1.1;
}

.display-stage {
  font-size: 13px;
}
</style>