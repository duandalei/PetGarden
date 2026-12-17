export type SpeciesId = 'cat' | 'dog' | 'rabbit' | 'panda' | 'fox' | 'dragon'
export type PetLevel = 1 | 2 | 3 | 4 | 5

/** 基础状态（持续表现）：待机 / 好奇 / 开心 / 困了 / 低落（sad 仅教师私有视图使用）。 */
export type PetState = 'idle' | 'curious' | 'happy' | 'sleepy' | 'sad'

/** 动作层（一次性播放，播完回到基础状态）。walk 为栖息地走动步态（WanderPet 周期触发）。 */
export type PetAction = 'jump' | 'interact' | 'levelup' | 'evolve' | 'wake' | 'comfort' | 'walk'

/** 特效质量分级：full 全开，balanced 粒子减半，smooth 关粒子与光环旋转。 */
export type PetQuality = 'full' | 'balanced' | 'smooth'

/** 旧三态心情（兼容保留，新代码请用 PetState）。 */
export type PetMood = 'happy' | 'neutral' | 'sad'

/**
 * 旧反应名兼容：'cheer' 是 jump 的旧名，外部调用方（计分/升级流程）仍在传，
 * 内部统一经 normalizeAction 映射为 PetAction。comfort / evolve 与新动作同名。
 */
export type PetReactionType = PetAction | 'cheer'

export interface PetReaction {
  type: PetReactionType
  nonce: number
}

/** 旧 mood -> 基础状态映射（state prop 优先于 mood）。 */
export const MOOD_TO_STATE: Record<PetMood, PetState> = {
  happy: 'happy',
  neutral: 'idle',
  sad: 'sad',
}

export function moodToState(mood: PetMood | undefined): PetState {
  return mood ? MOOD_TO_STATE[mood] : 'idle'
}
