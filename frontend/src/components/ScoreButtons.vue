<script setup lang="ts">
defineProps<{
  disabled: boolean
  name: string
}>()

// 触屏优先：点按钮直接弹原因气泡（不再依赖右键，触屏根本触发不了）
const emit = defineEmits<{
  reason: [direction: 1 | -1]
}>()
</script>

<template>
  <div class="score-buttons">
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
      +1 表扬
    </button>
  </div>
</template>

<style scoped>
.score-buttons {
  display: flex;
  gap: 10px;
}

.score-btn {
  flex: 1;
  min-height: 56px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface);
  color: var(--ink-soft);
  font-size: 17px;
  font-weight: 700;
  transition:
    transform 0.12s ease,
    background 0.12s ease;
}

.score-btn:active:not(:disabled) {
  transform: scale(0.97);
}

.score-up {
  flex: 1.6;
  border-color: var(--moss);
  background: var(--moss);
  color: #fffdf7;
}

.score-up:active:not(:disabled) {
  background: var(--moss-deep);
}

.score-down:active:not(:disabled) {
  background: var(--surface-sunken);
}
</style>
