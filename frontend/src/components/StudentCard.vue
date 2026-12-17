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
const weeklyText = computed(
  () => `${props.student.weekly_score > 0 ? '+' : ''}${props.student.weekly_score}`,
)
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
      <span
        v-if="compact"
        class="compact-growth"
        :title="`成长 ${student.growth}/90，本周 ${weeklyText}`"
      >
        <span class="score-label">成长</span>
        <span class="score-num num-display">{{ student.growth }}</span>
        <span class="score-week">本周 {{ weeklyText }}</span>
      </span>
    </div>

    <template v-if="compact">
      <div class="compact-head">
        <span class="student-name">{{ student.name }}</span>
        <button
          type="button"
          class="present-btn compact-present"
          :aria-pressed="student.is_present"
          :aria-label="student.is_present ? `标记${student.name}请假` : `标记${student.name}已到`"
          @click.stop="emit('togglePresent')"
        >
          {{ student.is_present ? '出勤' : '请假中' }}
        </button>
      </div>
      <div class="card-actions" @click.stop>
        <ScoreButtons
          compact
          :disabled="(disabled ?? false) || !student.is_present"
          :name="student.name"
          @reason="(direction) => emit('reason', direction)"
        />
      </div>
    </template>

    <template v-else>
      <div class="name-row">
        <span class="student-name">{{ student.name }}</span>
        <span v-if="!student.is_present" class="badge absent-badge">休息中</span>
      </div>
      <div class="student-meta">
        <span v-if="student.student_no">学号 {{ student.student_no }}</span>
        <span v-if="student.seat_no">座位 {{ student.seat_no }}</span>
      </div>
      <div class="pet-name">{{ student.pet_name || student.species_name }} · {{ student.state_word }}</div>
      <div class="score-line">
        <span class="score-label">成长</span>
        <span class="score-num num-display">{{ student.growth }}</span>
        <span class="score-unit">/90 · 本周 {{ weeklyText }}</span>
      </div>
      <div class="badge-row">
        <span class="badge">{{ levelLabel }} · {{ student.stage }}</span>
      </div>
      <div class="progress-track" aria-hidden="true">
        <span class="progress-fill" :style="{ width: `${student.score_percent}%` }" />
      </div>
      <div class="card-actions" @click.stop>
        <ScoreButtons
          :disabled="(disabled ?? false) || !student.is_present"
          :name="student.name"
          @reason="(direction) => emit('reason', direction)"
        />
        <button
          type="button"
          class="present-btn"
          :aria-pressed="student.is_present"
          :aria-label="student.is_present ? `标记${student.name}请假` : `标记${student.name}已到`"
          @click="emit('togglePresent')"
        >
          {{ student.is_present ? '出勤 ✓（点按请假）' : '请假中（点按恢复）' }}
        </button>
      </div>
    </template>
  </article>
</template>

<style scoped>
.student-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  padding: 12px 12px 12px;
  border-radius: var(--radius-md);
  cursor: pointer;
  overflow: hidden;
  transition:
    transform 0.16s var(--ease-out),
    box-shadow 0.16s var(--ease-out),
    border-color 0.16s var(--ease-out);
}

.student-card:hover {
  transform: translateY(-2px);
  border-color: var(--line-strong);
  box-shadow: var(--shadow-pop);
}

.student-card.absent {
  background: var(--surface-sunken);
}

.student-card.absent .pet-area {
  filter: saturate(0.4);
  opacity: 0.7;
}

.student-card.compact {
  gap: 4px;
  padding: 7px 8px 8px;
  border-radius: 14px;
}

.pet-area {
  position: relative;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  flex: 1;
  min-height: 0;
  margin: -2px -2px 0;
  padding: 4px 4px 0;
  border-radius: 12px;
  background:
    radial-gradient(90% 80% at 50% 100%, color-mix(in oklch, var(--species-accent) 20%, transparent), transparent 72%),
    var(--surface-sunken);
}

.compact .pet-area {
  flex: 0 0 auto;
  align-items: center;
  padding: 4px 2px 2px;
  border-radius: 10px;
}

.compact-growth {
  position: absolute;
  top: 3px;
  left: 3px;
  display: inline-flex;
  align-items: baseline;
  gap: 2px;
  max-width: calc(100% - 6px);
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  background: oklch(1 0 0 / 0.86);
  box-shadow: 0 1px 2px oklch(0.3 0.03 160 / 0.08);
  white-space: nowrap;
}

.compact-growth .score-label {
  font-size: 10px;
}

.compact-growth .score-num {
  font-size: 14px;
}

.compact-growth .score-week {
  margin-left: 2px;
  font-size: 10px;
}

.compact-head,
.name-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.name-row {
  margin-top: 2px;
}

.student-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-size: 18px;
  font-weight: 800;
  line-height: 1.3;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.compact .student-name {
  font-size: 15px;
  line-height: 1.25;
}

.absent-badge {
  background: var(--surface-sunken);
  color: var(--ink-soft);
}

.student-meta {
  display: flex;
  gap: 8px;
  color: var(--ink-faint);
  font-size: 12px;
  line-height: 1.4;
}

.pet-name {
  overflow: hidden;
  color: var(--ink-soft);
  font-size: 13px;
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.score-line,
.compact-score {
  display: flex;
  align-items: baseline;
  gap: 4px;
  min-width: 0;
}

.compact-score {
  gap: 3px;
}

.score-label {
  color: var(--ink-soft);
  font-size: 12px;
  font-weight: 700;
}

.compact .score-label {
  font-size: 11px;
}

.score-num {
  font-size: 28px;
  font-weight: 800;
  line-height: 1;
}

.compact .score-num {
  font-size: 18px;
}

.score-unit {
  color: var(--ink-faint);
  font-size: 12px;
  white-space: nowrap;
}

.score-week {
  margin-left: auto;
  overflow: hidden;
  color: var(--ink-faint);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.badge-row {
  display: flex;
  gap: 6px;
}

.card-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.present-btn {
  width: 100%;
  min-height: 42px;
  margin-top: 2px;
  border: 1px dashed var(--line-strong);
  border-radius: 11px;
  background: transparent;
  color: var(--ink-soft);
  font-size: 13px;
  font-weight: 700;
  touch-action: manipulation;
  transition: background-color 0.15s var(--ease-out), border-color 0.15s var(--ease-out);
}

.present-btn:active {
  background: var(--surface-sunken);
  transform: scale(0.98);
}

.present-btn:hover {
  border-color: var(--moss);
  color: var(--moss-deep);
}

.compact-present {
  width: auto;
  flex-shrink: 0;
  min-height: 30px;
  margin-top: 0;
  padding: 0 8px;
  border-style: solid;
  border-color: transparent;
  border-radius: var(--radius-pill);
  background: var(--moss-soft);
  color: var(--moss-deep);
  font-size: 11px;
  line-height: 1;
}

.card-actions .present-btn {
  margin-top: 0;
}
</style>
