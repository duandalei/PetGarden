import type { CSSProperties } from 'vue'

import { SPECIES_VISUALS } from './visuals'
import type { PetMood, PetState, SpeciesId } from './types'

export function hash(seed: number | string): number {
  const s = String(seed)
  let h = 2166136261
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return Math.abs(h)
}

/** 各基础状态的摇尾基准周期（秒）：开心快、困倦/低落慢。旧 mood 值一并兼容。 */
const SWAY_BASE: Record<PetState | PetMood, number> = {
  happy: 1.5,
  curious: 2.2,
  idle: 2.7,
  neutral: 2.7,
  sad: 4.2,
  sleepy: 4.6,
}

/** 由 seed 生成动画相位抖动的 CSS 变量，保证全班宠物不同步。 */
export function usePetMotionStyle(
  seed: number | string,
  species: SpeciesId,
  state: PetState | PetMood,
): CSSProperties {
  const h = hash(seed)
  const visual = SPECIES_VISUALS[species]
  return {
    '--blink-duration': `${(4 + (h % 30) / 10).toFixed(1)}s`,
    '--blink-delay': `${(-(h % 50) / 10).toFixed(1)}s`,
    '--sway-duration': `${(SWAY_BASE[state] + (h % 9) / 10).toFixed(1)}s`,
    '--sway-delay': `${(-(h % 20) / 10).toFixed(1)}s`,
    '--ear-delay': `${(-(h % 30) / 10).toFixed(1)}s`,
    '--bob-delay': `${(-(h % 28) / 10).toFixed(1)}s`,
    // happy 偶尔小跳 / 物种待机签名 / Zzz 的相位，同样按 seed 错开
    '--hop-delay': `${(-(h % 36) / 10).toFixed(1)}s`,
    '--signature-delay': `${(-(h % 80) / 10).toFixed(1)}s`,
    '--zzz-delay': `${(-(h % 30) / 10).toFixed(1)}s`,
    '--tail-x': `${visual.tailX}px`,
    '--tail-y': `${visual.tailY}px`,
    '--pet-body': visual.body,
    '--pet-belly': visual.belly,
    '--pet-accent': visual.accent,
    '--pet-inner': visual.inner,
    '--pet-ink': visual.ink,
  } as CSSProperties
}
