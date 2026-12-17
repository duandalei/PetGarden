<script setup lang="ts">
import { MINUS_REASONS, PLUS_REASONS } from '../utils/constants'

defineProps<{
  open: boolean
  direction: 1 | -1
  studentName: string
}>()

// pick('') 表示不选原因直接加/减 1 分
const emit = defineEmits<{
  pick: [reason: string]
  cancel: []
}>()
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="bubble-mask" @click.self="emit('cancel')">
      <div
        class="reason-bubble"
        :class="direction > 0 ? 'is-plus' : 'is-minus'"
        role="dialog"
        aria-modal="true"
        aria-label="选择原因"
      >
        <span class="sheet-handle" aria-hidden="true" />
        <header class="bubble-head">
          <span class="direction-tag">{{ direction > 0 ? '表扬' : '提醒' }}</span>
          <h2>{{ studentName }}</h2>
          <span class="bubble-delta">{{ direction > 0 ? '+1' : '−1' }}</span>
        </header>
        <p class="bubble-hint">选一个原因，或直接加减 1 分</p>
        <div class="reason-grid">
          <button
            v-for="reason in direction > 0 ? PLUS_REASONS : MINUS_REASONS"
            :key="reason"
            type="button"
            class="reason-btn"
            :class="direction > 0 ? 'reason-plus' : 'reason-minus'"
            @click="emit('pick', reason)"
          >
            {{ reason }}
          </button>
          <button type="button" class="reason-btn reason-direct" @click="emit('pick', '')">
            {{ direction > 0 ? '直接 +1' : '直接 −1' }}
          </button>
        </div>
        <button type="button" class="btn bubble-cancel" @click="emit('cancel')">取消</button>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.bubble-mask {
  position: fixed;
  inset: 0;
  z-index: var(--z-modal);
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: 20px;
  background: var(--overlay);
  animation: overlay-in 0.18s ease-out both;
}

.reason-bubble {
  width: min(880px, 100%);
  max-height: 92dvh;
  overflow-y: auto;
  padding: 12px 24px 22px;
  border-radius: 26px;
  background: var(--surface);
  box-shadow: var(--shadow-pop);
  animation: sheet-in 0.24s var(--ease-out) both;
}

.sheet-handle {
  display: block;
  width: 44px;
  height: 5px;
  margin: 0 auto 12px;
  border-radius: var(--radius-pill);
  background: var(--line-strong);
}

.bubble-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.bubble-head h2 {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-size: 24px;
  font-weight: 800;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.direction-tag {
  padding: 3px 10px;
  border-radius: var(--radius-pill);
  background: var(--moss-soft);
  color: var(--moss-deep);
  font-size: 13px;
  font-weight: 800;
}

.is-minus .direction-tag {
  background: var(--danger-soft);
  color: var(--danger);
}

.bubble-delta {
  color: var(--moss);
  font-size: 22px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.is-minus .bubble-delta {
  color: var(--danger);
}

.bubble-hint {
  margin-top: 4px;
  color: var(--ink-faint);
  font-size: 13px;
}

.reason-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(168px, 1fr));
  gap: 10px;
  margin-top: 14px;
}

.reason-btn {
  min-height: 64px;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface);
  color: var(--ink);
  font-size: 17px;
  font-weight: 700;
  transition:
    transform 0.12s var(--ease-out),
    background-color 0.15s var(--ease-out),
    border-color 0.15s var(--ease-out);
  touch-action: manipulation;
}

.reason-btn:hover {
  border-color: var(--moss);
}

.reason-btn:active {
  transform: scale(0.98);
}

.reason-plus {
  border-color: oklch(0.85 0.07 150);
  background: var(--moss-soft);
  color: var(--moss-deep);
}

.reason-plus:hover {
  border-color: var(--moss);
  background: oklch(0.89 0.07 150);
}

.reason-minus {
  border-color: var(--line);
  color: var(--ink-soft);
}

.reason-minus:hover {
  border-color: var(--danger);
  background: var(--danger-soft);
  color: var(--danger);
}

.reason-direct {
  border-style: dashed;
  border-color: var(--line-strong);
  color: var(--ink-soft);
}

.bubble-cancel {
  width: 100%;
  margin-top: 12px;
  border-color: transparent;
  background: var(--surface-sunken);
  color: var(--ink-soft);
}

.bubble-cancel:hover:not(:disabled) {
  border-color: transparent;
  background: var(--line);
  color: var(--ink);
}

@keyframes overlay-in {
  from { opacity: 0; }
  to { opacity: 1; }
}

@keyframes sheet-in {
  from {
    opacity: 0;
    transform: translateY(24px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .bubble-mask,
  .reason-bubble {
    animation: none;
  }
}
</style>
