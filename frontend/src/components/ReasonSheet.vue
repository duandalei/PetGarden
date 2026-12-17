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
      <div class="reason-bubble" role="dialog" aria-modal="true" aria-label="选择原因">
        <h2>
          {{ direction > 0 ? '表扬' : '提醒' }} · {{ studentName }}
          <span class="bubble-delta">{{ direction > 0 ? '+1' : '−1' }}</span>
        </h2>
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
  z-index: 80;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: 24px;
  background: rgba(37, 42, 38, 0.38);
}

.reason-bubble {
  width: min(880px, 100%);
  padding: 24px;
  border-radius: 28px;
  background: var(--surface);
  box-shadow: var(--shadow-pop);
}

.reason-bubble h2 {
  margin-bottom: 16px;
  font-size: 26px;
}

.bubble-delta {
  color: var(--moss-deep);
}

.reason-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
}

.reason-btn {
  min-height: 72px;
  padding: 12px 16px;
  border: 2px solid var(--line);
  border-radius: 18px;
  background: var(--surface);
  font-size: 20px;
  font-weight: 700;
  transition: transform 0.1s ease, background 0.1s ease;
}

.reason-btn:active {
  transform: scale(0.97);
}

.reason-plus {
  border-color: var(--moss);
  background: var(--moss-soft);
  color: var(--moss-deep);
}

.reason-minus {
  color: var(--ink-soft);
}

.reason-direct {
  border-style: dashed;
  color: var(--ink-soft);
}

.bubble-cancel {
  width: 100%;
  margin-top: 14px;
}
</style>
