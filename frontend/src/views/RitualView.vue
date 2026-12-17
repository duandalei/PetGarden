<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { api, ApiError } from '../api/client'
import type { RitualData } from '../api/types'
import AppIcon from '../components/AppIcon.vue'
import CelebrationOverlay from '../components/CelebrationOverlay.vue'
import ExitButton from '../components/ExitButton.vue'
import GardenScene from '../components/GardenScene.vue'
import PetSprite from '../components/pets/PetSprite.vue'
import type { PetLevel } from '../components/pets/types'
import { useToastStore } from '../stores/toast'
import { classColorHex } from '../utils/constants'

const route = useRoute()
const router = useRouter()
const toast = useToastStore()
const classId = computed(() => Number(route.params.id))
const data = ref<RitualData | null>(null)
const step = ref(0)
const honorIdx = ref(0)
const celebration = ref(false)
const error = ref('')

const steps = computed(() => {
  const list = ['花园回顾', '达标小组', '本周之星']
  if (data.value?.graduations.length) list.push('毕业典礼')
  list.push('下周预告')
  return list
})
const currentStep = computed(() => steps.value[step.value])

onMounted(async () => {
  try {
    data.value = await api.get<RitualData>(`/api/classes/${classId.value}/ritual`)
  } catch (err) {
    error.value = err instanceof ApiError ? err.message : '加载失败。'
  }
})

function next() {
  if (currentStep.value === '本周之星' && data.value && honorIdx.value < data.value.honors.length - 1) {
    honorIdx.value += 1
    return
  }
  if (step.value < steps.value.length - 1) step.value += 1
}

function prev() {
  if (currentStep.value === '本周之星' && honorIdx.value > 0) {
    honorIdx.value -= 1
    return
  }
  if (step.value > 0) step.value -= 1
}

async function finish() {
  try {
    data.value = await api.post<RitualData>(`/api/classes/${classId.value}/ritual/complete`)
    celebration.value = true
    toast.push('本周荣誉已记录进花园档案。', 'success')
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '记录失败。', 'error')
  }
}
</script>

<template>
  <div class="ritual-page">
    <header class="ritual-bar">
      <button type="button" class="btn btn-small ritual-back" @click="router.push(`/class/${classId}`)">
        <AppIcon name="arrow-left" :size="16" />
        返回课堂
      </button>
      <h1>周五仪式</h1>
      <ol class="ritual-steps" aria-label="仪式步骤">
        <li v-for="(name, i) in steps" :key="name" :class="{ active: i === step, done: i < step }">
          <span class="step-num">{{ i + 1 }}</span>
          {{ name }}
        </li>
      </ol>
      <ExitButton />
    </header>

    <p v-if="error" class="ritual-error">{{ error }}</p>
    <p v-else-if="!data" class="ritual-error">正在准备仪式…</p>

    <main v-else class="ritual-main">
      <section v-if="currentStep === '花园回顾'" class="ritual-card">
        <h2>{{ data.weekly_event.icon }} 本周事件 · {{ data.weekly_event.name }}</h2>
        <p class="ritual-goal">{{ data.weekly_event.goal_text }}</p>
        <div class="ritual-progress">
          <div class="ritual-progress-fill" :style="{ width: `${Math.round(data.weekly_event.progress_ratio * 100)}%` }" />
        </div>
        <p class="ritual-big">
          {{ data.weekly_event.completed ? '完成啦！花园长出了新伙伴 🎉' : `大家一起努力到了 ${data.weekly_event.current} / ${data.weekly_event.target}` }}
        </p>
        <GardenScene :elements="data.garden_elements" class="ritual-garden" />
      </section>

      <section v-else-if="currentStep === '达标小组'" class="ritual-card">
        <h2><AppIcon name="star" :size="32" /> 本周达标小组</h2>
        <div v-if="data.reached_groups.length" class="reached-grid">
          <div v-for="g in data.reached_groups" :key="g.id" class="reached-group" :style="{ '--group-color': classColorHex(g.color) }">
            <p class="reached-name">{{ g.name }}</p>
            <p>{{ g.stage_name }} · 栖息地亮起来啦</p>
          </div>
        </div>
        <p v-else class="ritual-big">这周每个小组都在努力生长，下周继续加油！</p>
      </section>

      <section v-else-if="currentStep === '本周之星'" class="ritual-card">
        <h2><AppIcon name="sparkles" :size="32" /> 本周之星（{{ honorIdx + 1 }} / {{ data.honors.length }}）</h2>
        <template v-if="data.honors[honorIdx]">
          <div class="honor-pet pet-walk-in">
            <PetSprite
              :species="data.honors[honorIdx].student.species"
              :level="data.honors[honorIdx].student.level as PetLevel"
              :seed="data.honors[honorIdx].student.id" :size="220"
              :reaction="{ type: 'jump', nonce: honorIdx + 1 }"
            />
          </div>
          <p class="honor-title">{{ data.honors[honorIdx].title }}</p>
          <p class="honor-name">{{ data.honors[honorIdx].student.name }}</p>
        </template>
        <p v-else class="ritual-big">本周还没有生成荣誉，多表扬同学们吧。</p>
        <p class="coverage">
          本学期已有 {{ data.coverage.honored }} / {{ data.coverage.total }} 位同学上过台
        </p>
      </section>

      <section v-else-if="currentStep === '毕业典礼'" class="ritual-card">
        <h2><AppIcon name="trophy" :size="32" /> 毕业典礼</h2>
        <p class="ritual-goal">这些伙伴长大啦，即将走向荣誉区，迎接新伙伴。</p>
        <div class="grad-grid">
          <div v-for="s in data.graduations" :key="s.id" class="grad-item">
            <div class="pet-walk-to-honor">
              <PetSprite :species="s.species" :level="5" :seed="s.id" :size="160"
                :reaction="{ type: 'evolve', nonce: 1 }" />
            </div>
            <p>{{ s.name }}的{{ s.pet_name || s.species_name }}</p>
          </div>
        </div>
      </section>

      <section v-else class="ritual-card">
        <h2>{{ data.next_event.icon }} 下周事件预告 · {{ data.next_event.name }}</h2>
        <p class="ritual-big">{{ data.next_event.goal_text }}</p>
        <GardenScene :elements="data.garden_elements" class="ritual-garden" />
        <p v-if="data.already_recorded" class="coverage">本周荣誉已记录 ✓</p>
      </section>
    </main>

    <footer class="ritual-foot">
      <button type="button" class="btn ritual-nav" :disabled="step === 0 && honorIdx === 0" @click="prev">上一步</button>
      <button
        v-if="data && step === steps.length - 1" type="button"
        class="btn btn-primary ritual-nav" @click="finish"
      >
        {{ data.already_recorded ? '再次庆祝' : '记录荣誉 · 全班庆祝' }}
      </button>
      <button v-else type="button" class="btn btn-primary ritual-nav" @click="next">下一步</button>
    </footer>

    <CelebrationOverlay
      :open="celebration" title="本周仪式完成！" subtitle="每一份努力都让花园更茂盛。"
      :pets="(data?.honors ?? []).map((h) => ({ species: h.student.species, level: h.student.level as PetLevel, seed: h.student.id, name: h.student.name }))"
      @close="celebration = false; router.push(`/class/${classId}`)"
    />
  </div>
</template>

<style scoped>
.ritual-page {
  display: flex;
  flex-direction: column;
  height: 100dvh;
  padding: 16px 24px 20px;
  overflow: hidden;
  background-color: oklch(0.975 0.02 150);
  background-image:
    radial-gradient(900px 480px at 88% -10%, oklch(0.94 0.07 85 / 0.7), transparent 65%),
    radial-gradient(800px 460px at 0% 100%, oklch(0.94 0.05 155 / 0.65), transparent 65%);
}

.ritual-bar {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 16px;
  flex-shrink: 0;
}

.ritual-bar h1 {
  margin: 0;
  font-size: 25px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.ritual-back {
  border-color: transparent;
  background: var(--surface);
  color: var(--ink-soft);
}

.ritual-steps {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0 auto 0 12px;
  padding: 0;
  list-style: none;
}

.ritual-steps li {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 13px 6px 6px;
  border-radius: var(--radius-pill);
  background: var(--surface);
  color: var(--ink-soft);
  font-size: 13px;
  font-weight: 700;
  box-shadow: 0 1px 2px oklch(0.3 0.03 160 / 0.05);
}

.step-num {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--surface-sunken);
  color: var(--ink-soft);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.ritual-steps li.done {
  color: var(--moss-deep);
}

.ritual-steps li.done .step-num {
  background: var(--moss-soft);
  color: var(--moss-deep);
}

.ritual-steps li.active {
  background: var(--moss);
  color: #fff;
}

.ritual-steps li.active .step-num {
  background: oklch(1 0 0 / 0.22);
  color: #fff;
}

.ritual-main {
  display: flex;
  flex: 1;
  min-height: 0;
}

.ritual-card {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 14px;
  padding: 26px;
  border: 1px solid var(--line);
  border-radius: 28px;
  background: var(--surface);
  box-shadow: var(--shadow-card);
  text-align: center;
  overflow-y: auto;
}

.ritual-card h2 {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--ink);
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.ritual-card h2 .app-icon {
  color: var(--moss);
}

.ritual-goal {
  color: var(--ink-soft);
  font-size: 18px;
}

.ritual-big {
  font-size: 24px;
  font-weight: 800;
}

.ritual-progress {
  width: min(720px, 90%);
  height: 16px;
  border-radius: var(--radius-pill);
  background: var(--surface-sunken);
  overflow: hidden;
}

.ritual-progress-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--moss), oklch(0.63 0.15 140));
  transition: width 0.5s var(--ease-out);
}

.ritual-garden {
  width: min(860px, 94%);
}

.reached-grid {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 16px;
}

.reached-group {
  min-width: 220px;
  padding: 20px 24px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background:
    radial-gradient(100% 100% at 50% 0%, color-mix(in oklch, var(--group-color, var(--moss)) 16%, transparent), transparent 70%),
    var(--surface-sunken);
}

.reached-group p {
  color: var(--ink-soft);
  font-size: 14px;
}

.reached-name {
  margin-bottom: 4px;
  color: var(--ink);
  font-size: 26px;
  font-weight: 800;
}

.honor-pet {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 230px;
}

.honor-title {
  margin: 0;
  color: var(--moss-deep);
  font-size: 24px;
  font-weight: 800;
}

.honor-name {
  margin: 0;
  font-size: 54px;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.coverage {
  color: var(--ink-soft);
  font-size: 14px;
}

.grad-grid {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 22px;
}

.grad-item {
  font-size: 17px;
  font-weight: 700;
}

.ritual-foot {
  display: flex;
  justify-content: center;
  gap: 14px;
  padding-top: 16px;
  flex-shrink: 0;
}

.ritual-nav {
  min-width: 220px;
  min-height: 60px;
  font-size: 18px;
  border-radius: 16px;
}

.ritual-error {
  padding: 60px 0;
  color: var(--ink-soft);
  text-align: center;
}

@media (max-width: 699px) {
  .ritual-bar {
    flex-wrap: wrap;
  }

  .ritual-card h2 {
    font-size: 24px;
  }

  .honor-name {
    font-size: 40px;
  }
}
</style>
