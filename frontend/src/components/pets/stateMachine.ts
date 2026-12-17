import type { PetAction, PetReactionType, PetState } from './types'

/**
 * 宠物动画状态机（纯 TS，无 Vue 依赖）：
 * - 基础状态（PetState）持续表现，动作层（PetAction）一次性播放、播完回最新基础状态；
 * - 优先级 evolve > levelup > jump > wake > walk > interact > comfort
 *   （walk 是环境步态：低于 jump/wake 等事件动作，高于 interact 互动）；
 * - 高优先级动作立即打断低优先级（被打断的动作丢弃，不续播）；
 * - 低优先级不打断高优先级，排队至多 1 个（排队槽只保留优先级最高者，同级先到先得）；
 * - 同动作 300ms 内重触发合并（不重启、不排队）；超过窗口且仍在播则重启该动作。
 * 时钟可注入，便于单测用假时钟推进。
 */

export const ACTION_PRIORITY: Record<PetAction, number> = {
  evolve: 60,
  levelup: 50,
  jump: 40,
  wake: 30,
  walk: 25,
  interact: 20,
  comfort: 10,
}

/** 动作时长（ms），与 pet.css 中对应 keyframes 时长保持一致。 */
export const ACTION_DURATIONS: Record<PetAction, number> = {
  jump: 900,
  interact: 900,
  levelup: 1600,
  evolve: 1800,
  wake: 800,
  comfort: 900,
  walk: 1600,
}

/** 同动作合并重触发的时间窗口（ms）。 */
export const MERGE_WINDOW_MS = 300

export interface PetClock {
  now(): number
  setTimeout(callback: () => void, ms: number): unknown
  clearTimeout(handle: unknown): void
}

export const systemClock: PetClock = {
  now: () => Date.now(),
  setTimeout: (callback, ms) => globalThis.setTimeout(callback, ms),
  clearTimeout: (handle) => globalThis.clearTimeout(handle as ReturnType<typeof setTimeout>),
}

export type TriggerResult = 'started' | 'restarted' | 'merged' | 'queued' | 'dropped'

export interface PetSnapshot {
  /** 最新基础状态（动作播放期间也随 setBaseState 更新）。 */
  baseState: PetState
  /** 当前播放的动作，null 表示只呈现基础状态。 */
  action: PetAction | null
  /** 排队等待的动作（至多 1 个）。 */
  queued: PetAction | null
  /**
   * 每次动作真正开始播放（含排队后开始、打断后开始、重启）时递增。
   * 渲染层据此判断“新动作开始”，触发粒子等一次性特效；合并/排队/丢弃不递增。
   */
  actionSeq: number
}

export interface PetStateMachineOptions {
  initialState?: PetState
  clock?: PetClock
  onChange?: (snapshot: PetSnapshot) => void
}

/** 旧反应名映射：cheer -> jump，其余同名直通。 */
export function normalizeAction(type: PetReactionType): PetAction {
  return type === 'cheer' ? 'jump' : type
}

export class PetStateMachine {
  private baseState: PetState
  private action: PetAction | null = null
  private queued: PetAction | null = null
  private actionSeq = 0
  private timer: unknown = null
  private readonly lastAcceptedAt = new Map<PetAction, number>()
  private readonly clock: PetClock
  private readonly onChange: ((snapshot: PetSnapshot) => void) | undefined
  private disposed = false

  constructor(options: PetStateMachineOptions = {}) {
    this.baseState = options.initialState ?? 'idle'
    this.clock = options.clock ?? systemClock
    this.onChange = options.onChange
  }

  get snapshot(): PetSnapshot {
    return {
      baseState: this.baseState,
      action: this.action,
      queued: this.queued,
      actionSeq: this.actionSeq,
    }
  }

  /** 更新基础状态；动作播放中只记录，播完回到这个最新状态。 */
  setBaseState(state: PetState): void {
    if (state === this.baseState) return
    this.baseState = state
    this.emit()
  }

  trigger(type: PetReactionType): TriggerResult {
    if (this.disposed) return 'dropped'
    const action = normalizeAction(type)
    const now = this.clock.now()
    const last = this.lastAcceptedAt.get(action)

    // 同动作 300ms 内重触发：合并（正在播 / 已排队 / 刚被打断都算，避免连点刷屏）。
    if (last !== undefined && now - last <= MERGE_WINDOW_MS && this.action !== null) {
      return 'merged'
    }
    if (this.action === action) {
      // 超过合并窗口且仍在播：重启该动作。
      this.start(action, now)
      return 'restarted'
    }
    if (this.action === null) {
      this.start(action, now)
      return 'started'
    }
    if (ACTION_PRIORITY[action] > ACTION_PRIORITY[this.action]) {
      // 高优先级打断低优先级；排队槽若与新动作相同则清空，避免播完再重复。
      if (this.queued === action) this.queued = null
      this.start(action, now)
      return 'started'
    }
    // 低/同优先级：排队至多 1 个，只保留优先级最高者。
    if (this.queued === action) return 'merged'
    if (this.queued === null || ACTION_PRIORITY[action] > ACTION_PRIORITY[this.queued]) {
      this.queued = action
      this.lastAcceptedAt.set(action, now)
      this.emit()
      return 'queued'
    }
    return 'dropped'
  }

  dispose(): void {
    this.disposed = true
    this.clearTimer()
  }

  private start(action: PetAction, now: number): void {
    this.clearTimer()
    this.action = action
    this.actionSeq += 1
    this.lastAcceptedAt.set(action, now)
    this.timer = this.clock.setTimeout(() => this.finish(), ACTION_DURATIONS[action])
    this.emit()
  }

  private finish(): void {
    this.timer = null
    this.action = null
    if (this.queued !== null) {
      const next = this.queued
      this.queued = null
      this.start(next, this.clock.now())
      return
    }
    this.emit()
  }

  private clearTimer(): void {
    if (this.timer !== null) {
      this.clock.clearTimeout(this.timer)
      this.timer = null
    }
  }

  private emit(): void {
    this.onChange?.(this.snapshot)
  }
}
