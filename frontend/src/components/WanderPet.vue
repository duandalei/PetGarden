<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import PetSprite from './pets/PetSprite.vue'
import { ACTION_DURATIONS } from './pets/stateMachine'
import type { PetLevel, PetQuality, PetReaction, PetState, SpeciesId } from './pets/types'
import { hash } from './pets/usePetMotion'

/**
 * 栖息地走动组件：包裹 PetSprite，宠物在原地小范围左右走动。
 *
 * - 位移：外层 .wander-track 用 CSS transition 做 translateX 往返（只动 transform），
 *   幅度为 size 的 10%–18%（seed 决定），保守不出格；容器 overflow visible。
 * - 朝向：.wander-facing 按行进方向 scaleX 翻转。
 * - 步态同步：每次开始位移时同步触发 walk 反应（1.6s），位移时长与
 *   ACTION_DURATIONS.walk 一致，步态与位移同起同止。
 * - 节奏：seed 决定初始延迟、停顿长短与首走方向，45 只同屏不整齐划一；
 *   每只只有一个 setTimeout 链，停顿时零开销。
 * - 静止条件：sleepy 状态不走动（回中静止，class is-resting）；
 *   reduced-motion（系统偏好或 :root[data-motion='reduced']）不触发 walk、不位移。
 * - 外部 reaction 透传：外部反应优先呈现，walk 优先级低（25），
 *   不会打断 jump/levelup 等事件动作（状态机仲裁）。
 *
 * 迎新/毕业编排：把 pet.css 的 .pet-walk-in / .pet-walk-to-honor 类加在本组件
 * 外层容器上即可（见 pet.css 注释），与内部走动互不干扰。
 */
const props = withDefaults(
  defineProps<{
    species: SpeciesId
    level: PetLevel
    state?: PetState
    seed: number | string
    size?: number
    quality?: PetQuality
    reaction?: PetReaction | null
    label?: string
    decorative?: boolean
  }>(),
  {
    state: 'idle',
    size: 120,
    quality: 'full',
    reaction: null,
    label: undefined,
    decorative: false,
  },
)

const WALK_MS = ACTION_DURATIONS.walk

/* seed 派生节奏参数：幅度 / 停顿 / 初始延迟 / 首走方向 */
const seedHash = computed(() => hash(props.seed))
const amplitude = computed(() => Math.round(props.size * (0.1 + (seedHash.value % 5) * 0.02)))
const pauseMs = computed(() => {
  const base = 2400 + ((seedHash.value >> 3) % 2600)
  // smooth 档走动更稀疏，省电且更安静
  return props.quality === 'smooth' ? Math.round(base * 1.6) : base
})
const initialDelayMs = computed(() => (seedHash.value >> 5) % 3000)

const offsetX = ref(0)
const facing = ref<1 | -1>(1)
const walking = ref(false)
const resting = computed(() => props.state === 'sleepy')

/* 当前呈现的反应：外部 reaction 与内部 walk 共用一个槽位，状态机按优先级仲裁 */
const currentReaction = ref<PetReaction | null>(props.reaction)
let walkNonce = 0
watch(
  () => props.reaction?.nonce,
  () => {
    if (props.reaction) currentReaction.value = props.reaction
  },
)

function reducedMotion(): boolean {
  if (typeof window === 'undefined') return false
  if (document.documentElement.dataset.motion === 'reduced') return true
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

let timer: ReturnType<typeof setTimeout> | null = null
let disposed = false
/** 下一次走动的目标侧：+1 右 / -1 左，seed 决定首走方向，之后交替往返 */
let nextSide: 1 | -1 = (seedHash.value >> 7) % 2 === 0 ? 1 : -1

function clearTimer(): void {
  if (timer !== null) {
    clearTimeout(timer)
    timer = null
  }
}

function schedule(ms: number, fn: () => void): void {
  clearTimer()
  timer = setTimeout(fn, ms)
}

function startWalk(): void {
  if (disposed) return
  if (resting.value || reducedMotion()) {
    // 静止期不走动；过一会儿再检查（状态/偏好可能已变化）
    walking.value = false
    offsetX.value = 0
    schedule(pauseMs.value, startWalk)
    return
  }
  facing.value = nextSide
  offsetX.value = nextSide * amplitude.value
  nextSide = nextSide === 1 ? -1 : 1
  walking.value = true
  walkNonce += 1
  currentReaction.value = { type: 'walk', nonce: walkNonce }
  schedule(WALK_MS, () => {
    walking.value = false
    schedule(pauseMs.value, startWalk)
  })
}

watch(resting, (isResting) => {
  if (isResting) {
    // 立即停下回中，不再触发 walk；恢复后再重新排程
    clearTimer()
    walking.value = false
    offsetX.value = 0
    schedule(pauseMs.value, startWalk)
  }
})

onMounted(() => {
  schedule(initialDelayMs.value, startWalk)
})

onUnmounted(() => {
  disposed = true
  clearTimer()
})

const trackStyle = computed(() => ({
  transform: `translateX(${offsetX.value}px)`,
  transitionDuration: `${WALK_MS}ms`,
}))
const facingStyle = computed(() => ({
  transform: `scaleX(${facing.value})`,
}))
</script>

<template>
  <div
    class="wander-pet"
    :class="{ 'is-walking': walking, 'is-resting': resting }"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <div class="wander-track" :style="trackStyle">
      <div class="wander-facing" :style="facingStyle">
        <PetSprite
          :species="species"
          :level="level"
          :state="state"
          :seed="seed"
          :size="size"
          :quality="quality"
          :reaction="currentReaction"
          :label="label"
          :decorative="decorative"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.wander-pet {
  position: relative;
  display: inline-block;
  overflow: visible;
  flex: none;
}

.wander-track {
  width: 100%;
  height: 100%;
  /* 位移时长由内联 transitionDuration 与 walk 步态对齐（1600ms） */
  transition-property: transform;
  transition-timing-function: ease-in-out;
  will-change: transform;
}

.wander-facing {
  width: 100%;
  height: 100%;
  transition: transform 180ms ease-in-out;
  will-change: transform;
}

/* 减少动效双通道：静止居中（JS 侧同时不触发 walk） */
@media (prefers-reduced-motion: reduce) {
  .wander-track,
  .wander-facing {
    transition: none;
    transform: none !important;
  }
}

:global(:root[data-motion='reduced']) .wander-track,
:global(:root[data-motion='reduced']) .wander-facing {
  transition: none;
  transform: none !important;
}
</style>
