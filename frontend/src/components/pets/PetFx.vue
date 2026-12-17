<script setup lang="ts">
import type { CSSProperties } from 'vue'

import type { ParticleSlot, ParticleSpec } from './fx'

/**
 * fx-front 特效层：按对象池槽位渲染固定数量节点（空闲槽位 opacity 0），
 * 粒子形状为 SVG 内联图形（星星/爱心/光点/Zzz），全部本地、离线可用。
 * sleepy 时另有 3 个循环上升的 Zzz（固定节点，CSS 动画驱动）。
 */
defineProps<{
  slots: readonly ParticleSlot[]
  showZzz: boolean
}>()

function slotStyle(spec: ParticleSpec): CSSProperties {
  return {
    '--fx-dx': `${spec.dx.toFixed(1)}px`,
    '--fx-dy': `${spec.dy.toFixed(1)}px`,
    '--fx-scale': spec.scale.toFixed(2),
    '--fx-rot': `${spec.rotate.toFixed(0)}deg`,
    '--fx-delay': `${spec.delayMs}ms`,
    '--fx-dur': `${spec.durationMs}ms`,
  } as CSSProperties
}
</script>

<template>
  <g class="fx-front" aria-hidden="true">
    <g
      v-for="slot in slots"
      :key="slot.id"
      class="fx-slot"
      :transform="slot.spec ? `translate(${slot.spec.x} ${slot.spec.y})` : undefined"
    >
      <g
        v-if="slot.active && slot.spec"
        :key="slot.generation"
        class="fx-particle is-active"
        :class="`fx-kind-${slot.spec.kind}`"
        :style="slotStyle(slot.spec)"
      >
        <path
          v-if="slot.spec.kind === 'star'"
          class="fx-shape fx-star"
          d="M0 -8 L2 -2.5 L7.6 -2.4 L3.2 1.2 L4.7 6.8 L0 3.6 L-4.7 6.8 L-3.2 1.2 L-7.6 -2.4 L-2 -2.5 Z"
        />
        <path
          v-else-if="slot.spec.kind === 'heart'"
          class="fx-shape fx-heart"
          d="M0 6.5 C-8.5 0.5 -7.5 -7 -3.6 -7 C-1.2 -7 0 -5.2 0 -3.6 C0 -5.2 1.2 -7 3.6 -7 C7.5 -7 8.5 0.5 0 6.5 Z"
        />
        <text
          v-else-if="slot.spec.kind === 'zzz'"
          class="fx-shape fx-zzz-glyph"
          text-anchor="middle"
          dominant-baseline="central"
        >Z</text>
        <path
          v-else
          class="fx-shape fx-spark"
          d="M0 -7 L1.9 -1.9 L7 0 L1.9 1.9 L0 7 L-1.9 1.9 L-7 0 L-1.9 -1.9 Z"
        />
      </g>
    </g>

    <!-- sleepy 循环 Zzz：固定 3 节点，错峰上升 -->
    <g v-if="showZzz" class="fx-zzz-group">
      <text
        v-for="i in 3"
        :key="i"
        class="fx-zzz"
        :style="{ '--i': i - 1 }"
        x="140"
        y="72"
        text-anchor="middle"
      >Z</text>
    </g>
  </g>
</template>
