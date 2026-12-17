<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(
  defineProps<{
    title: string
    hint?: string
    actionLabel?: string
  }>(),
  { hint: undefined, actionLabel: undefined },
)

const emit = defineEmits<{ action: [] }>()
</script>

<template>
  <div class="empty-state">
    <span class="empty-art" aria-hidden="true">
      <svg viewBox="0 0 120 120" width="120" height="120">
        <ellipse cx="60" cy="100" rx="38" ry="7" fill="var(--moss)" opacity="0.12" />
        <circle cx="60" cy="60" r="38" fill="var(--moss-soft)" />
        <path
          d="M60 86V54M60 68c-12 0-20-8-20-19 12 0 20 7 20 19Zm0-8c10 0 17-7 17-16-10 0-17 6-17 16Z"
          fill="none" stroke="var(--moss)" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"
        />
        <circle cx="34" cy="36" r="5" fill="var(--honey)" opacity="0.8" />
        <circle cx="90" cy="44" r="3.5" fill="var(--sky)" opacity="0.8" />
      </svg>
    </span>
    <p class="empty-title">{{ title }}</p>
    <p v-if="hint" class="empty-hint">{{ hint }}</p>
    <button v-if="actionLabel" type="button" class="btn btn-primary" @click="emit('action')">
      <AppIcon name="plus" :size="17" />
      {{ actionLabel }}
    </button>
  </div>
</template>

<style scoped>
.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 48px 24px;
  text-align: center;
}

.empty-art {
  display: block;
  margin-bottom: 4px;
}

.empty-title {
  font-size: 19px;
  font-weight: 800;
}

.empty-hint {
  max-width: 420px;
  color: var(--ink-soft);
  font-size: 14px;
  line-height: 1.7;
}

.empty-state .btn {
  margin-top: 8px;
}
</style>
