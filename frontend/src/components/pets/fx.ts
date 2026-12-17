import type { PetAction, PetQuality } from './types'
import { hash } from './usePetMotion'

/**
 * fx-front 粒子：对象池复用固定数量的槽位节点，超限直接丢弃，
 * 避免 45 只宠物同屏时频繁创建/销毁 DOM 节点。形状为 SVG 内联图形，零外部资源。
 */

export type ParticleKind = 'star' | 'heart' | 'zzz' | 'spark'

export interface ParticleSpec {
  kind: ParticleKind
  /** 起点（viewBox 200×200 坐标）。 */
  x: number
  y: number
  /** 位移终点偏移（px，CSS 变量驱动 transform）。 */
  dx: number
  dy: number
  scale: number
  rotate: number
  delayMs: number
  durationMs: number
}

export interface ParticleSlot {
  id: number
  active: boolean
  /** 每次复用递增，渲染层据此重启 CSS 动画。 */
  generation: number
  spec: ParticleSpec | null
}

/** 池容量：full 24 个槽位，balanced 12 个，smooth 不渲染粒子。 */
export const POOL_CAPACITY: Record<PetQuality, number> = {
  full: 24,
  balanced: 12,
  smooth: 0,
}

/** 各动作的粒子配方（full 档数量；balanced 减半，smooth 为 0）。 */
export const ACTION_PARTICLES: Record<
  PetAction,
  { kinds: ParticleKind[]; count: number; layout: 'burst' | 'rise' | 'ring' }
> = {
  jump: { kinds: ['star', 'spark'], count: 6, layout: 'burst' },
  interact: { kinds: ['heart'], count: 5, layout: 'rise' },
  levelup: { kinds: ['star', 'spark'], count: 12, layout: 'burst' },
  evolve: { kinds: ['spark', 'star'], count: 16, layout: 'ring' },
  wake: { kinds: ['spark'], count: 4, layout: 'burst' },
  comfort: { kinds: ['heart'], count: 3, layout: 'rise' },
  // walk 是高频环境步态，不喷粒子（45 只同屏时避免粒子风暴）
  walk: { kinds: ['spark'], count: 0, layout: 'burst' },
}

export function particleCount(action: PetAction, quality: PetQuality): number {
  if (quality === 'smooth') return 0
  const base = ACTION_PARTICLES[action].count
  return quality === 'balanced' ? Math.ceil(base / 2) : base
}

/** 确定性伪随机（seed + 序号），保证同 seed 宠物粒子轨迹稳定、不同宠物不完全同步。 */
function rand(seed: number, i: number): number {
  return (hash(`${seed}:${i}`) % 1000) / 1000
}

/**
 * 按动作配方生成粒子规格。layout:
 * - burst：从宠物中心向外爆开（跳跃/升级/醒来）
 * - rise：从头顶两侧袅袅上升（爱心）
 * - ring：沿圆环向外扩散（进化粒子环）
 */
export function buildParticles(
  action: PetAction,
  quality: PetQuality,
  seed: number | string,
  nonce: number,
): ParticleSpec[] {
  const count = particleCount(action, quality)
  if (count === 0) return []
  const recipe = ACTION_PARTICLES[action]
  const baseSeed = hash(seed) + nonce * 7919
  const specs: ParticleSpec[] = []
  for (let i = 0; i < count; i++) {
    const kind = recipe.kinds[i % recipe.kinds.length]
    const r1 = rand(baseSeed, i * 3)
    const r2 = rand(baseSeed, i * 3 + 1)
    const r3 = rand(baseSeed, i * 3 + 2)
    if (recipe.layout === 'ring') {
      const angle = (i / count) * Math.PI * 2 + r1 * 0.3
      const radius = 46 + r2 * 10
      specs.push({
        kind,
        x: 100 + Math.cos(angle) * radius,
        y: 108 + Math.sin(angle) * radius * 0.92,
        dx: Math.cos(angle) * (26 + r3 * 18),
        dy: Math.sin(angle) * (26 + r3 * 18) - 10,
        scale: 0.8 + r2 * 0.7,
        rotate: (r3 - 0.5) * 160,
        delayMs: Math.round(r1 * 160),
        durationMs: 1100 + Math.round(r2 * 500),
      })
    } else if (recipe.layout === 'rise') {
      const side = i % 2 === 0 ? -1 : 1
      specs.push({
        kind,
        x: 100 + side * (26 + r1 * 26),
        y: 96 - r2 * 22,
        dx: side * (6 + r3 * 14),
        dy: -(42 + r1 * 30),
        scale: 0.75 + r2 * 0.65,
        rotate: side * (8 + r3 * 18),
        delayMs: Math.round(i * 90 + r1 * 80),
        durationMs: 950 + Math.round(r2 * 450),
      })
    } else {
      const angle = -Math.PI / 2 + (r1 - 0.5) * 2.4
      const dist = 34 + r2 * 38
      specs.push({
        kind,
        x: 100 + (r3 - 0.5) * 56,
        y: 118 + (r1 - 0.5) * 44,
        dx: Math.cos(angle) * dist,
        dy: Math.sin(angle) * dist - 14,
        scale: 0.7 + r3 * 0.8,
        rotate: (r2 - 0.5) * 200,
        delayMs: Math.round(r1 * 140),
        durationMs: 750 + Math.round(r2 * 450),
      })
    }
  }
  return specs
}

/**
 * 固定容量对象池：spawn 只占用空闲槽位，超限丢弃并返回实际生成数；
 * release/clear 归还槽位。槽位对象本身永不增删，渲染层按槽位渲染固定节点数。
 */
export class ParticlePool {
  readonly slots: ParticleSlot[]

  constructor(capacity: number) {
    this.slots = Array.from({ length: Math.max(0, capacity) }, (_, id) => ({
      id,
      active: false,
      generation: 0,
      spec: null,
    }))
  }

  get capacity(): number {
    return this.slots.length
  }

  get activeCount(): number {
    return this.slots.reduce((n, s) => n + (s.active ? 1 : 0), 0)
  }

  /** 占用空闲槽位生成粒子，超限部分丢弃。返回实际生成数。 */
  spawn(specs: readonly ParticleSpec[]): number {
    let spawned = 0
    for (const spec of specs) {
      const slot = this.slots.find((s) => !s.active)
      if (!slot) break
      slot.active = true
      slot.spec = spec
      slot.generation += 1
      spawned += 1
    }
    return spawned
  }

  release(id: number): void {
    const slot = this.slots[id]
    if (slot) {
      slot.active = false
      slot.spec = null
    }
  }

  clear(): void {
    for (const slot of this.slots) {
      slot.active = false
      slot.spec = null
    }
  }
}
