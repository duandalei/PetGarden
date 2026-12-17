<script setup lang="ts">
import { computed } from 'vue'

import type { Student } from '../api/types'
import { SPECIES_VISUALS } from './pets/visuals'
import PetSprite from './pets/PetSprite.vue'
import ScoreButtons from './ScoreButtons.vue'
import type { PetReaction } from './pets/types'

const props = withDefaults(
  defineProps<{
    student: Student
    reaction?: PetReaction | null
    disabled?: boolean
    petSize?: number
    compact?: boolean
  }>(),
  { petSize: 112, compact: false },
)

const emit = defineEmits<{
  reason: [direction: 1 | -1]
  open: []
  togglePresent: []
}>()

const accent = computed(() => SPECIES_VISUALS[props.student.species].accent)
const levelLabel = computed(() => `L${props.student.level}`)
</script>

<template>
  <article
    class="student-card card"
    :class="{ absent: !student.is_present, compact }"
    :style="{ '--species-accent': accent }"
    tabindex="0"
    :aria-label="`${student.name}，宠物${student.pet_name || student.species_name}，等级 ${levelLabel} ${student.stage}，${student.state_word}`"
    @click="emit('open')"
    @keydown.enter="emit('open')"
  >
    <div class="pet-area">
      <PetSprite
        :species="student.species"
        :level="student.level as 1 | 2 | 3 | 4 | 5"
        :state="student.pet_state"
        :reaction="reaction"
        :seed="student.id"
        :size="petSize"
        quality="balanced"
        decorative
      />
    </div>
    <div class="student-name">
      {{ student.name }}
      <span v-if="!student.is_present" class="badge absent-badge">休息中</span>
    </div>
    <div v-if="!compact" class="student-meta">
      <span v-if="student.student_no">学号 {{ student.student_no }}</span>
      <span v-if="student.seat_no">座位 {{ student.seat_no }}</span>
    </div>
    <div class="pet-name">{{ student.pet_name || student.species_name }} · {{ student.state_word }}</div>
    <div class="score-line">
      <span class="score-label">成长</span>
      <span class="score-num num-display">{{ student.growth }}</span>
      <span class="score-unit">/90 · 本周 {{ student.weekly_score > 0 ? '+' : '' }}{{ student.weekly_score }}</span>
    </div>
    <div v-if="!compact" class="badge-row">
      <span class="badge">{{ levelLabel }} · {{ student.stage }}</span>
    </div>
    <div v-if="!compact" class="progress-track" aria-hidden="true">
      <span class="progress-fill" :style="{ width: `${student.score_percent}%` }" />
    </div>
    <div @click.stop>
      <ScoreButtons
        :disabled="(disabled ?? false) || !student.is_present"
        :name="student.name"
        @reason="(direction) => emit('reason', direction)"
      />
      <button
        type="button"
        class="present-btn"
        :aria-label="student.is_present ? `标记${student.name}请假` : `标记${student.name}已到`"
        @click="emit('togglePresent')"
      >
        {{ student.is_present ? '出勤 ✓（点按请假）' : '请假中（点按恢复）' }}
      </button>
    </div>
  </article>
</template>

<style scoped>
.pet-name { font-size: 13px; color: var(--ink-soft); font-weight: 700; }
.score-label { font-size: 12px; color: var(--ink-soft); font-weight: 700; margin-right: 4px; }
.student-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px 14px;
  border-top: 3px solid var(--species-accent);
  cursor: pointer;
  transition:
    transform 0.16s ease,
    box-shadow 0.16s ease,
    border-color 0.16s ease;
}

.student-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-pop);
}

.student-card.absent {
  opacity: 0.62;
  filter: saturate(0.45);
}

.student-card.compact {
  gap: 2px;
  padding: 8px 10px 10px;
}

.absent-badge {
  margin-left: 6px;
  background: var(--surface-sunken);
  color: var(--ink-soft);
  vertical-align: 2px;
}

.present-btn {
  width: 100%;
  min-height: 52px;
  margin-top: 8px;
  border: 1px dashed var(--line-strong);
  border-radius: 12px;
  background: transparent;
  color: var(--ink-soft);
  font-size: 15px;
  font-weight: 700;
}

.present-btn:active {
  background: var(--surface-sunken);
  transform: scale(0.98);
}

.pet-area {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  flex: 1;
  min-height: 0;
  margin: -2px -4px 0;
  border-radius: var(--radius-md);
  background: var(--surface-sunken);
}

.student-name {
  overflow: hidden;
  font-size: 20px;
  font-weight: 700;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.student-meta {
  display: flex;
  gap: 8px;
  color: var(--ink-faint);
  font-size: 12px;
}

.score-line {
  display: flex;
  align-items: baseline;
  gap: 4px;
}

.score-num {
  font-size: 32px;
  font-weight: 700;
  line-height: 1;
}

.score-unit {
  color: var(--ink-faint);
  font-size: 12px;
}

.badge-row {
  display: flex;
  gap: 6px;
}
</style>