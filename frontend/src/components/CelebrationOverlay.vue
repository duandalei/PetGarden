<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, watch } from 'vue'

import PetSprite from './pets/PetSprite.vue'
import type { PetLevel, PetQuality, PetReaction, SpeciesId } from './pets/types'

/**
 * 全班/小组庆祝编排覆盖层：
 * - 打开时宠物排排跳（stagger 延迟依次触发 jump，每 ~2.6s 一轮，关闭即停）；
 * - CSS 纸屑/星星粒子固定 48 个 DOM（≤60），只动 transform/opacity，离线零资源；
 * - reduced-motion（系统偏好或 :root[data-motion='reduced']）只淡入：
 *   不跳、不撒纸屑，宠物静态开心站立；
 * - 大按钮「太棒了」关闭（触屏大热区），Esc 也可关闭；点背景不关闭，避免误触。
 * - 宠物多时自动缩小尺寸并降质量档（>12 balanced、>24 smooth），保证同屏流畅。
 */
export interface CelebrationPet {
  species: SpeciesId
  level: PetLevel
  seed: number | string
  name?: string
}

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    subtitle?: string
    pets?: CelebrationPet[]
  }>(),
  { subtitle: undefined, pets: () => [] },
)

const emit = defineEmits<{ close: [] }>()

const CONFETTI_COUNT = 48
const STAGGER_MS = 130
const ROUND_MS = 2600

const petSize = computed(() => {
  const n = props.pets.length
  if (n <= 6) return 112
  if (n <= 12) return 88
  if (n <= 24) return 68
  return 52
})

const petQuality = computed<PetQuality>(() => {
  const n = props.pets.length
  if (n > 24) return 'smooth'
  if (n > 12) return 'balanced'
  return 'full'
})

/* 纸屑规格：确定性伪随机生成，固定数量、打开期间不增删 DOM */
const CONFETTI_COLORS = ['#e58aa5', '#f2c14e', '#7fae6d', '#6ba6bc', '#b48ec7', '#e79a5c']
const confetti = Array.from({ length: CONFETTI_COUNT }, (_, i) => {
  const r = (n: number) => ((i * 2654435761 + n * 40503) >>> 8) % 1000 / 1000
  return {
    id: i,
    left: `${(r(1) * 100).toFixed(1)}%`,
    delay: `${(r(2) * 1.6).toFixed(2)}s`,
    duration: `${(2.6 + r(3) * 1.8).toFixed(2)}s`,
    drift: `${Math.round((r(4) - 0.5) * 120)}px`,
    rotate: `${Math.round(360 + r(5) * 540)}deg`,
    color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
    shape: i % 3 === 0 ? 'is-star' : i % 3 === 1 ? 'is-round' : 'is-rect',
  }
})

const reactions = ref<Array<PetReaction | null>>([])
const closeButton = ref<HTMLButtonElement | null>(null)

let timers: ReturnType<typeof setTimeout>[] = []
let roundTimer: ReturnType<typeof setInterval> | null = null
let round = 0

function reducedMotion(): boolean {
  if (typeof window === 'undefined') return false
  if (document.documentElement.dataset.motion === 'reduced') return true
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

function clearTimers(): void {
  for (const t of timers) clearTimeout(t)
  timers = []
  if (roundTimer !== null) {
    clearInterval(roundTimer)
    roundTimer = null
  }
}

function triggerRound(): void {
  round += 1
  const nonce = round
  props.pets.forEach((_, i) => {
    timers.push(
      setTimeout(() => {
        const next = [...reactions.value]
        next[i] = { type: 'jump', nonce }
        reactions.value = next
      }, i * STAGGER_MS),
    )
  })
}

watch(
  () => props.open,
  async (open) => {
    clearTimers()
    reactions.value = props.pets.map(() => null)
    if (!open) return
    await nextTick()
    closeButton.value?.focus()
    if (reducedMotion() || props.pets.length === 0) return
    triggerRound()
    roundTimer = setInterval(triggerRound, ROUND_MS)
  },
  { immediate: true },
)

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') emit('close')
}

onUnmounted(clearTimers)
</script>

<template>
  <div
    v-if="open"
    class="celebration-overlay"
    role="dialog"
    aria-modal="true"
    :aria-label="title"
    @keydown="onKeydown"
  >
    <div class="celebration-confetti" aria-hidden="true">
      <span
        v-for="piece in confetti"
        :key="piece.id"
        class="confetti-piece"
        :class="piece.shape"
        :style="{
          left: piece.left,
          backgroundColor: piece.color,
          animationDelay: piece.delay,
          animationDuration: piece.duration,
          '--confetti-drift': piece.drift,
          '--confetti-rotate': piece.rotate,
        }"
      />
    </div>

    <div class="celebration-card">
      <h2 class="celebration-title">{{ title }}</h2>
      <p v-if="subtitle" class="celebration-subtitle">{{ subtitle }}</p>

      <div v-if="pets.length" class="celebration-pets">
        <figure v-for="(pet, i) in pets" :key="`${pet.seed}-${i}`" class="celebration-pet">
          <PetSprite
            :species="pet.species"
            :level="pet.level"
            state="happy"
            :seed="pet.seed"
            :size="petSize"
            :quality="petQuality"
            :reaction="reactions[i] ?? null"
            decorative
          />
          <figcaption v-if="pet.name" class="celebration-pet-name">{{ pet.name }}</figcaption>
        </figure>
      </div>

      <button ref="closeButton" type="button" class="celebration-close" @click="emit('close')">
        太棒了
      </button>
    </div>
  </div>
</template>

<style scoped>
.celebration-overlay {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: rgba(37, 42, 38, 0.45);
  animation: celebration-fade 0.3s ease-out both;
}

@keyframes celebration-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

.celebration-card {
  position: relative;
  z-index: 1;
  max-width: min(880px, 100%);
  max-height: 100%;
  overflow-y: auto;
  padding: 32px 36px 28px;
  border-radius: var(--radius-lg, 24px);
  background: var(--surface, #fffdf7);
  box-shadow: var(--shadow-pop, 0 16px 48px rgba(63, 52, 35, 0.16));
  text-align: center;
  animation: celebration-pop 0.45s cubic-bezier(0.22, 0.9, 0.32, 1.2) both;
}

@keyframes celebration-pop {
  from {
    opacity: 0;
    transform: translateY(18px) scale(0.94);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.celebration-title {
  margin: 0;
  font-size: clamp(28px, 4.5vw, 42px);
  line-height: 1.2;
  color: var(--ink, #252a26);
}

.celebration-subtitle {
  margin: 10px 0 0;
  font-size: clamp(16px, 2.4vw, 20px);
  color: var(--ink-soft, #5f665d);
}

.celebration-pets {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  align-items: flex-end;
  gap: 6px 10px;
  margin-top: 18px;
}

.celebration-pet {
  margin: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.celebration-pet-name {
  margin-top: 2px;
  font-size: 14px;
  color: var(--ink-soft, #5f665d);
}

/* 触屏大热区：高 68px、宽至少 220px */
.celebration-close {
  margin-top: 24px;
  min-width: 220px;
  min-height: 68px;
  padding: 14px 44px;
  border: none;
  border-radius: var(--radius-pill, 999px);
  background: var(--moss, #4f6f52);
  color: #fffdf7;
  font-size: 24px;
  font-weight: 700;
  cursor: pointer;
  touch-action: manipulation;
}

.celebration-close:active {
  transform: scale(0.97);
}

.celebration-close:focus-visible {
  outline: 3px solid var(--focus, #2f6fb3);
  outline-offset: 3px;
}

/* 纸屑层：固定 48 个节点，只动 transform/opacity */
.celebration-confetti {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
}

.confetti-piece {
  position: absolute;
  top: -24px;
  width: 10px;
  height: 14px;
  opacity: 0;
  animation-name: confetti-fall;
  animation-timing-function: cubic-bezier(0.2, 0.6, 0.4, 1);
  animation-iteration-count: infinite;
  will-change: transform, opacity;
}

.confetti-piece.is-round {
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.confetti-piece.is-star {
  width: 14px;
  height: 14px;
  clip-path: polygon(
    50% 0%, 62% 35%, 98% 35%, 68% 57%, 79% 91%,
    50% 70%, 21% 91%, 32% 57%, 2% 35%, 38% 35%
  );
}

@keyframes confetti-fall {
  0% {
    opacity: 0;
    transform: translate3d(0, -4vh, 0) rotate(0deg);
  }
  8% {
    opacity: 1;
  }
  85% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translate3d(var(--confetti-drift, 0px), 108vh, 0)
      rotate(var(--confetti-rotate, 540deg));
  }
}

/* 减少动效双通道：只淡入，无纸屑、无弹跳（JS 侧同时不触发 jump） */
@media (prefers-reduced-motion: reduce) {
  .celebration-overlay {
    animation: celebration-fade 0.2s ease-out both;
  }

  .celebration-card {
    animation: celebration-fade 0.2s ease-out both;
  }

  .celebration-confetti {
    display: none;
  }

  .celebration-close:active {
    transform: none;
  }
}

:global(:root[data-motion='reduced']) .celebration-overlay {
  animation: celebration-fade 0.2s ease-out both;
}

:global(:root[data-motion='reduced']) .celebration-card {
  animation: celebration-fade 0.2s ease-out both;
}

:global(:root[data-motion='reduced']) .celebration-confetti {
  display: none;
}

:global(:root[data-motion='reduced']) .celebration-close:active {
  transform: none;
}
</style>
