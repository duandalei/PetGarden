<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { api, ApiError } from '../api/client'
import type { Collection, Student, SwitchPetResponse } from '../api/types'
import { useRosterStore } from '../stores/roster'
import { useToastStore } from '../stores/toast'
import ConfirmDialog from './ConfirmDialog.vue'
import PetSprite from './pets/PetSprite.vue'
import type { PetLevel } from './pets/types'

const props = defineProps<{
  open: boolean
  student: Student | null
}>()

const emit = defineEmits<{
  close: []
  switched: [student: Student]
}>()

const roster = useRosterStore()
const toast = useToastStore()

const collection = ref<Collection | null>(null)
const loading = ref(false)
const confirmTarget = ref<string | null>(null)
const switching = ref(false)
const newPetName = ref('')

const currentStudentId = computed(() => props.student?.id ?? null)

watch(
  () => [props.open, currentStudentId.value],
  async () => {
    if (!props.open || currentStudentId.value === null) return
    loading.value = true
    try {
      collection.value = await api.get<Collection>(
        `/api/students/${currentStudentId.value}/collection`,
      )
    } catch (err) {
      toast.push(err instanceof ApiError ? err.message : '加载图鉴失败。', 'error')
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

function previewLevel(best: number): PetLevel {
  return (Math.max(1, Math.min(5, best)) as PetLevel)
}

function askSwitch(species: string) {
  confirmTarget.value = species
}

async function doSwitch() {
  if (!confirmTarget.value || currentStudentId.value === null) return
  switching.value = true
  try {
    const res = await api.post<SwitchPetResponse>(
      `/api/students/${currentStudentId.value}/switch-pet`,
      { species: confirmTarget.value, pet_name: newPetName.value.trim() || null },
    )
    roster.replaceStudent(res.student)
    roster.setReaction(res.student.id, 'evolve')
    toast.push(res.message, 'success', 4000)
    emit('switched', res.student)
    collection.value = await api.get<Collection>(
      `/api/students/${res.student.id}/collection`,
    )
    confirmTarget.value = null
  } catch (err) {
    toast.push(err instanceof ApiError ? err.message : '换宠失败。', 'error')
  } finally {
    switching.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="dialog-mask" @click.self="emit('close')">
      <div class="dialog collection-dialog" role="dialog" aria-modal="true" aria-label="伙伴相册">
        <h2>伙伴相册 · {{ student?.name }}</h2>
        <p class="collection-hint">
          当前伙伴成长满 90 毕业后住进荣誉区，可以迎接新伙伴并起名；任意普通宠物毕业即可解锁青龙。
        </p>
        <div v-if="collection?.graduated_pets.length" class="honor-zone">
          <h3>荣誉区</h3>
          <div class="honor-list">
            <div v-for="pet in collection.graduated_pets" :key="pet.id" class="honor-item">
              <PetSprite :species="pet.species as never" :level="5" state="sleepy" :seed="pet.id" :size="72" decorative />
              <div>{{ pet.name || pet.species_name }}</div>
              <span class="badge">已毕业</span>
            </div>
          </div>
        </div>
        <div v-if="collection?.can_switch_pet" class="field">
          <label for="new-pet-name">新伙伴的名字</label>
          <input id="new-pet-name" v-model="newPetName" class="input" maxlength="20" placeholder="先起名，再点下面的迎接" />
        </div>
        <div v-if="loading" class="collection-loading">加载中…</div>
        <div v-else-if="collection" class="collection-grid">
          <div
            v-for="item in collection.items"
            :key="item.species"
            class="collection-item"
            :class="{ current: item.is_current, locked: !item.unlocked }"
          >
            <div class="collection-pet" :class="{ grey: item.best_level === 0 }">
              <PetSprite
                :species="item.species"
                :level="previewLevel(item.best_level)"
                state="idle"
                :seed="item.species"
                :size="88"
                decorative
              />
            </div>
            <div class="collection-name">
              {{ item.name }}
              <span v-if="item.is_current" class="badge">当前</span>
            </div>
            <div class="dots" :aria-label="`最高等级 ${item.best_level}`">
              <span
                v-for="n in 5"
                :key="n"
                class="dot"
                :class="{ on: n <= item.best_level }"
              />
            </div>
            <p v-if="item.type === 'divine' && !item.unlocked" class="lock-hint">
              任意普通宠物毕业解锁
            </p>
            <button
              v-else
              type="button"
              class="btn btn-small"
              :disabled="!collection.can_switch_pet || item.is_current || switching"
              @click="askSwitch(item.species)"
            >
              {{ item.is_current ? '正在陪伴' : collection.can_switch_pet ? '迎接新伙伴' : '成长满 90 解锁' }}
            </button>
          </div>
        </div>
        <div class="dialog-actions">
          <button type="button" class="btn" @click="emit('close')">关闭</button>
        </div>
      </div>
    </div>
  </Teleport>
  <ConfirmDialog
    :open="confirmTarget !== null"
    title="确认换宠"
    message="换宠后当前积分会归零，新伙伴从 L1 开始成长。旧伙伴的图鉴进度会保留。确定吗？"
    confirm-label="确定换宠"
    @confirm="doSwitch"
    @cancel="confirmTarget = null"
  />
</template>

<style scoped>
.honor-zone { margin: 12px 0; padding: 12px; border-radius: 14px; background: var(--surface-sunken); }
.honor-zone h3 { margin: 0 0 8px; }
.honor-list { display: flex; flex-wrap: wrap; gap: 12px; }
.honor-item { display: flex; flex-direction: column; align-items: center; gap: 2px; font-weight: 700; }
.collection-dialog {
  max-width: 640px;
}

.collection-hint {
  margin-bottom: 14px;
  color: var(--ink-soft);
  font-size: 13px;
}

.collection-loading {
  padding: 40px 0;
  color: var(--ink-faint);
  text-align: center;
}

.collection-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.collection-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  background: var(--surface);
}

.collection-item.current {
  border-color: var(--moss);
  box-shadow: 0 0 0 2px var(--moss-soft);
}

.collection-item.locked .collection-pet {
  opacity: 0.35;
}

.collection-pet.grey {
  opacity: 0.5;
}

.collection-name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 700;
}

.dots {
  display: flex;
  gap: 4px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--surface-sunken);
}

.dot.on {
  background: var(--moss);
}

.lock-hint {
  color: var(--ink-faint);
  font-size: 11px;
  text-align: center;
}
</style>