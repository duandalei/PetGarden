<script setup lang="ts">
withDefaults(
  defineProps<{
    disabled: boolean
    name: string
    compact?: boolean
  }>(),
  { compact: false },
)

// 触屏优先：点按钮直接弹原因气泡（不再依赖右键，触屏根本触发不了）
const emit = defineEmits<{
  reason: [direction: 1 | -1]
}>()
</script>

<template>
  <div class="score-buttons" :class="{ compact }">
    <button
      type="button"
      class="score-btn score-down"
      :disabled="disabled"
      :aria-label="`提醒${name}，选择原因`"
      @click="emit('reason', -1)"
    >
      −1
    </button>
    <button
      type="button"
      class="score-btn score-up"
      :disabled="disabled"
      :aria-label="`表扬${name}，选择原因`"
      @click="emit('reason', 1)"
    >
      {{ compact ? '+1' : '+1 表扬' }}
    </button>
  </div>
</template>

<style scoped>
.score-buttons {
  display: flex;
  gap: 8px;
}

.score-btn {
  flex: 1;
  min-height: 52px;
  padding: 0 10px;
  border: 1px solid var(--line-strong);
  border-radius: 12px;
  background: var(--surface);
  color: var(--ink-soft);
  font-size: 16px;
  font-weight: 800;
  line-height: 1;
  transition:
    transform 0.12s var(--ease-out),
    background-color 0.15s var(--ease-out),
    border-color 0.15s var(--ease-out);
  touch-action: manipulation;
}

.score-btn:active:not(:disabled) {
  transform: scale(0.97);
}

.score-btn:hover:not(:disabled) {
  border-color: var(--ink-soft);
  color: var(--ink);
}

.score-up {
  flex: 1.5;
  border-color: var(--moss);
  background: var(--moss);
  color: #fff;
}

.score-up:hover:not(:disabled) {
  border-color: var(--moss-deep);
  background: var(--moss-deep);
  color: #fff;
}

.score-down:active:not(:disabled) {
  background: var(--surface-sunken);
}

.score-buttons.compact {
  gap: 6px;
}

.score-buttons.compact .score-btn {
  min-height: 44px;
  padding: 0 6px;
  border-radius: 10px;
  font-size: 15px;
}
</style>
