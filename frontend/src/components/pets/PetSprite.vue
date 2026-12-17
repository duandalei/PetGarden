<script setup lang="ts">
import { computed, onUnmounted, ref, shallowRef, watch } from 'vue'

import CatPet from './CatPet.vue'
import DogPet from './DogPet.vue'
import DragonPet from './DragonPet.vue'
import FoxPet from './FoxPet.vue'
import PandaPet from './PandaPet.vue'
import PetFx from './PetFx.vue'
import RabbitPet from './RabbitPet.vue'
import StageAccessories from './StageAccessories.vue'
import './pet.css'
import { buildParticles, ParticlePool, POOL_CAPACITY } from './fx'
import { PetStateMachine } from './stateMachine'
import type { PetSnapshot } from './stateMachine'
import { moodToState } from './types'
import type {
  PetAction,
  PetLevel,
  PetMood,
  PetQuality,
  PetReaction,
  PetState,
  SpeciesId,
} from './types'
import { usePetMotionStyle } from './usePetMotion'
import { LEVEL_SCALES, SPECIES_VISUALS, STATE_WORDS } from './visuals'

const props = withDefaults(
  defineProps<{
    species: SpeciesId
    level: PetLevel
    /** 基础状态，优先于旧 mood；两者都不传时为 idle。 */
    state?: PetState
    /** 旧三态兼容：happy->happy，neutral->idle，sad->sad。 */
    mood?: PetMood
    reaction?: PetReaction | null
    seed: number | string
    size?: number
    label?: string
    decorative?: boolean
    /** 特效质量：full 全开 / balanced 粒子减半 / smooth 关粒子与光环旋转。 */
    quality?: PetQuality
  }>(),
  {
    state: undefined,
    mood: undefined,
    reaction: null,
    size: 120,
    label: undefined,
    decorative: false,
    quality: 'full',
  },
)

const SPECIES_COMPONENTS = {
  cat: CatPet,
  dog: DogPet,
  rabbit: RabbitPet,
  panda: PandaPet,
  fox: FoxPet,
  dragon: DragonPet,
} as const

const speciesComponent = computed(() => SPECIES_COMPONENTS[props.species])
const scale = computed(() => LEVEL_SCALES[props.level - 1])
const resolvedState = computed<PetState>(() => props.state ?? moodToState(props.mood))
const motionStyle = computed(() =>
  usePetMotionStyle(props.seed, props.species, resolvedState.value),
)

const ariaLabel = computed(() => {
  if (props.label) return props.label
  const name = SPECIES_VISUALS[props.species].name
  return `${name}，等级 ${props.level}，${STATE_WORDS[resolvedState.value]}`
})

/* ---------- 状态机：基础状态 + 动作层 ---------- */
const snapshot = shallowRef<PetSnapshot>({
  baseState: resolvedState.value,
  action: null,
  queued: null,
  actionSeq: 0,
})
const machine = new PetStateMachine({
  initialState: resolvedState.value,
  onChange: (snap) => {
    snapshot.value = snap
  },
})
watch(resolvedState, (state) => machine.setBaseState(state))
watch(
  () => props.reaction?.nonce,
  () => {
    if (props.reaction) machine.trigger(props.reaction.type)
  },
)

const rootClasses = computed(() => {
  const action = snapshot.value.action
  const classes = [
    `species-${props.species}`,
    `state-${resolvedState.value}`,
    `quality-${props.quality}`,
  ]
  if (action) {
    classes.push(`anim-${action}`, `reaction-${action}`)
    // 旧类名别名：cheer 即 jump
    if (action === 'jump') classes.push('reaction-cheer')
  }
  return classes
})

/* ---------- fx 粒子对象池 ---------- */
let pool = new ParticlePool(POOL_CAPACITY[props.quality])
const poolVersion = ref(0)
const fxSlots = computed(() => {
  void poolVersion.value
  return [...pool.slots]
})
const fxTimers: ReturnType<typeof setTimeout>[] = []

watch(
  () => props.quality,
  (quality) => {
    pool = new ParticlePool(POOL_CAPACITY[quality])
    poolVersion.value += 1
  },
)

function reducedMotion(): boolean {
  if (typeof window === 'undefined') return false
  if (document.documentElement.dataset.motion === 'reduced') return true
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

function spawnFx(action: PetAction, seq: number): void {
  if (props.quality === 'smooth' || reducedMotion()) return
  const specs = buildParticles(action, props.quality, props.seed, seq)
  if (specs.length === 0) return
  const before = new Map(pool.slots.map((s) => [s.id, s.generation]))
  pool.spawn(specs)
  poolVersion.value += 1
  const spawned = pool.slots.filter((s) => s.active && s.generation !== before.get(s.id))
  const life = Math.max(...specs.map((s) => s.delayMs + s.durationMs)) + 60
  fxTimers.push(
    setTimeout(() => {
      for (const slot of spawned) {
        // 槽位已被新粒子复用（generation 变化）则不回收
        if (pool.slots[slot.id]?.generation === slot.generation) pool.release(slot.id)
      }
      poolVersion.value += 1
    }, life),
  )
}

// 动作真正开始播放（含排队后开始/打断/重启）时喷粒子；合并与丢弃不触发
watch(
  () => snapshot.value.actionSeq,
  (seq) => {
    const action = snapshot.value.action
    if (action) spawnFx(action, seq)
  },
)

const showZzz = computed(() => resolvedState.value === 'sleepy' && props.quality !== 'smooth')

onUnmounted(() => {
  machine.dispose()
  for (const timer of fxTimers) clearTimeout(timer)
})
</script>

<template>
  <svg
    class="pet-svg"
    viewBox="0 0 200 200"
    :width="size"
    :height="size"
    :style="{ width: `${size}px`, height: `${size}px`, flexShrink: '0' }"
    v-bind="decorative ? { 'aria-hidden': 'true' } : { role: 'img', 'aria-label': ariaLabel }"
  >
    <g
      class="pet-scale"
      :transform="`translate(100 180) scale(${scale}) translate(-100 -180)`"
    >
      <g class="pet-root" :class="rootClasses" :style="motionStyle">
        <!-- 影子在动作层之外：跳跃时只缩放变淡，不跟跳 -->
        <ellipse class="pet-shadow" cx="100" cy="178" rx="52" ry="8" />

        <!-- fx-back：光柱 / 地面光环 / 进化光圈（宠物身后） -->
        <g class="fx-back" aria-hidden="true">
          <path class="fx-pillar fx-pillar-outer" d="M70 180 L84 14 L116 14 L130 180 Z" />
          <path class="fx-pillar fx-pillar-inner" d="M84 180 L92 22 L108 22 L116 180 Z" />
          <ellipse class="fx-halo-ring" cx="100" cy="176" rx="54" ry="10" />
          <circle class="fx-evolve-ring evolve-burst" cx="100" cy="108" r="50" />
          <circle class="fx-evolve-ring fx-evolve-ring-2" cx="100" cy="108" r="40" />
        </g>

        <!-- 动作层：整体位移/旋转/缩放只作用于这一层 -->
        <g class="pet-action">
          <StageAccessories :level="level" layer="back" />
          <component :is="speciesComponent" :level="level" :state="resolvedState" />
        </g>

        <!-- fx-front：粒子池 + sleepy Zzz（宠物身前） -->
        <PetFx :slots="fxSlots" :show-zzz="showZzz" />
      </g>
    </g>
  </svg>
</template>
