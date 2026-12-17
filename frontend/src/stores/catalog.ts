import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api } from '../api/client'
import type { PetCatalog } from '../api/types'

export const useCatalogStore = defineStore('catalog', () => {
  const catalog = ref<PetCatalog | null>(null)

  async function ensure(): Promise<PetCatalog> {
    if (!catalog.value) {
      catalog.value = await api.get<PetCatalog>('/api/pets')
    }
    return catalog.value
  }

  function levelFromScore(score: number): number {
    const thresholds = catalog.value?.level_thresholds ?? [0, 15, 35, 60, 90]
    let level = 1
    for (let i = 0; i < thresholds.length; i++) {
      if (score >= (thresholds[i] ?? 0)) level = i + 1
    }
    return Math.min(5, level)
  }

  function moodFromScore(score: number): 'happy' | 'neutral' | 'sad' {
    // 双轨：分数永不产生 sad
    return score > 0 ? 'happy' : 'neutral'
  }

  return { catalog, ensure, levelFromScore, moodFromScore }
})