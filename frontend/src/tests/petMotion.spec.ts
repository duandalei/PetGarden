import { describe, expect, it } from 'vitest'

import { buildParticles, ParticlePool, particleCount } from '../components/pets/fx'
import {
  ACTION_DURATIONS,
  ACTION_PRIORITY,
  normalizeAction,
  PetStateMachine,
} from '../components/pets/stateMachine'
import type { PetClock } from '../components/pets/stateMachine'
import { hash, usePetMotionStyle } from '../components/pets/usePetMotion'

describe('hash', () => {
  it('对同一 seed 稳定', () => {
    expect(hash(1)).toBe(hash(1))
    expect(hash('abc')).toBe(hash('abc'))
  })

  it('不同 seed 产生不同抖动', () => {
    const a = hash(1)
    const b = hash(2)
    expect(a).not.toBe(b)
  })
})

describe('usePetMotionStyle', () => {
  it('生成眨眼/摇尾 CSS 变量', () => {
    const style = usePetMotionStyle(1, 'cat', 'neutral') as Record<string, string>
    expect(style['--blink-duration']).toMatch(/^\d+(\.\d)?s$/)
    expect(style['--sway-duration']).toMatch(/^\d+(\.\d)?s$/)
    expect(style['--pet-accent']).toBe('#D98A4F')
  })

  it('心情影响摇尾速度', () => {
    const happy = usePetMotionStyle(1, 'cat', 'happy') as Record<string, string>
    const sad = usePetMotionStyle(1, 'cat', 'sad') as Record<string, string>
    const parse = (s: string) => parseFloat(s)
    expect(parse(happy['--sway-duration'])).toBeLessThan(parse(sad['--sway-duration']))
  })
})
describe('usePetMotionStyle 状态调速', () => {
  it('sleepy 摇尾比 happy 慢，且带签名/Zzz 相位变量', () => {
    const happy = usePetMotionStyle(1, 'cat', 'happy') as Record<string, string>
    const sleepy = usePetMotionStyle(1, 'cat', 'sleepy') as Record<string, string>
    expect(parseFloat(sleepy['--sway-duration'])).toBeGreaterThan(
      parseFloat(happy['--sway-duration']),
    )
    expect(happy['--signature-delay']).toMatch(/^-\d+(\.\d)?s$/)
    expect(happy['--zzz-delay']).toMatch(/^-\d+(\.\d)?s$/)
    expect(happy['--hop-delay']).toMatch(/^-\d+(\.\d)?s$/)
  })
})

/** 可注入假时钟：手动推进，定时器按到期顺序触发（含推进中新排的）。 */
class FakeClock implements PetClock {
  private t = 0
  private seq = 0
  private timers = new Map<number, { at: number; cb: () => void }>()

  now(): number {
    return this.t
  }

  setTimeout(cb: () => void, ms: number): unknown {
    const id = ++this.seq
    this.timers.set(id, { at: this.t + ms, cb })
    return id
  }

  clearTimeout(handle: unknown): void {
    this.timers.delete(handle as number)
  }

  advance(ms: number): void {
    const target = this.t + ms
    for (;;) {
      let nextId: number | null = null
      let nextAt = Infinity
      for (const [id, timer] of this.timers) {
        if (timer.at <= target && timer.at < nextAt) {
          nextId = id
          nextAt = timer.at
        }
      }
      if (nextId === null) break
      const timer = this.timers.get(nextId)!
      this.timers.delete(nextId)
      this.t = timer.at
      timer.cb()
    }
    this.t = target
  }
}

describe('PetStateMachine', () => {
  it('优先级 evolve > levelup > jump > wake > interact > comfort', () => {
    const order = ['evolve', 'levelup', 'jump', 'wake', 'interact', 'comfort'] as const
    for (let i = 0; i < order.length - 1; i++) {
      expect(ACTION_PRIORITY[order[i]]).toBeGreaterThan(ACTION_PRIORITY[order[i + 1]])
    }
    for (const action of order) expect(ACTION_DURATIONS[action]).toBeGreaterThan(0)
  })

  it('动作播完回到基础状态', () => {
    const clock = new FakeClock()
    const machine = new PetStateMachine({ clock, initialState: 'curious' })
    expect(machine.trigger('jump')).toBe('started')
    expect(machine.snapshot.action).toBe('jump')
    clock.advance(ACTION_DURATIONS.jump - 1)
    expect(machine.snapshot.action).toBe('jump')
    clock.advance(1)
    expect(machine.snapshot.action).toBeNull()
    expect(machine.snapshot.baseState).toBe('curious')
  })

  it('高优先级打断低优先级，被打断的动作不续播', () => {
    const clock = new FakeClock()
    const machine = new PetStateMachine({ clock })
    machine.trigger('comfort')
    clock.advance(200)
    expect(machine.trigger('evolve')).toBe('started')
    expect(machine.snapshot.action).toBe('evolve')
    clock.advance(ACTION_DURATIONS.evolve)
    expect(machine.snapshot.action).toBeNull()
    expect(machine.snapshot.queued).toBeNull()
  })

  it('低优先级不打断高优先级，排队后自动播放', () => {
    const clock = new FakeClock()
    const machine = new PetStateMachine({ clock })
    machine.trigger('evolve')
    expect(machine.trigger('comfort')).toBe('queued')
    expect(machine.snapshot.action).toBe('evolve')
    expect(machine.snapshot.queued).toBe('comfort')
    clock.advance(ACTION_DURATIONS.evolve)
    expect(machine.snapshot.action).toBe('comfort')
    clock.advance(ACTION_DURATIONS.comfort)
    expect(machine.snapshot.action).toBeNull()
  })

  it('排队至多 1 个：只保留优先级最高者，更低的丢弃', () => {
    const clock = new FakeClock()
    const machine = new PetStateMachine({ clock })
    machine.trigger('evolve')
    expect(machine.trigger('comfort')).toBe('queued')
    expect(machine.trigger('interact')).toBe('queued') // 顶掉 comfort
    expect(machine.snapshot.queued).toBe('interact')
    clock.advance(400) // 过合并窗口后，低优先级才走丢弃判定
    expect(machine.trigger('comfort')).toBe('dropped')
    expect(machine.trigger('jump')).toBe('queued') // 顶掉 interact
    expect(machine.snapshot.queued).toBe('jump')
    clock.advance(ACTION_DURATIONS.evolve)
    expect(machine.snapshot.action).toBe('jump')
  })

  it('同动作 300ms 内重触发合并，不重启也不延长', () => {
    const clock = new FakeClock()
    const machine = new PetStateMachine({ clock })
    machine.trigger('jump')
    const seq = machine.snapshot.actionSeq
    clock.advance(300)
    expect(machine.trigger('jump')).toBe('merged')
    expect(machine.snapshot.actionSeq).toBe(seq)
    clock.advance(ACTION_DURATIONS.jump - 300)
    expect(machine.snapshot.action).toBeNull() // 按首次开始时间结束
  })

  it('同动作超过合并窗口且仍在播则重启', () => {
    const clock = new FakeClock()
    const machine = new PetStateMachine({ clock })
    machine.trigger('jump')
    const seq = machine.snapshot.actionSeq
    clock.advance(400)
    expect(machine.trigger('jump')).toBe('restarted')
    expect(machine.snapshot.actionSeq).toBe(seq + 1)
    clock.advance(600) // 距重启 600ms，未到 900
    expect(machine.snapshot.action).toBe('jump')
    clock.advance(300)
    expect(machine.snapshot.action).toBeNull()
  })

  it('已排队的同动作重复触发合并', () => {
    const clock = new FakeClock()
    const machine = new PetStateMachine({ clock })
    machine.trigger('evolve')
    expect(machine.trigger('comfort')).toBe('queued')
    clock.advance(500)
    expect(machine.trigger('comfort')).toBe('merged')
    expect(machine.snapshot.queued).toBe('comfort')
  })

  it('动作期间更新基础状态，播完回最新状态', () => {
    const clock = new FakeClock()
    const seen: string[] = []
    const machine = new PetStateMachine({
      clock,
      onChange: (s) => seen.push(`${s.baseState}/${s.action ?? '-'}`),
    })
    machine.trigger('wake')
    machine.setBaseState('sleepy')
    machine.setBaseState('happy')
    clock.advance(ACTION_DURATIONS.wake)
    expect(machine.snapshot.baseState).toBe('happy')
    expect(machine.snapshot.action).toBeNull()
    expect(seen).toContain('sleepy/wake')
  })

  it('旧反应名 cheer 映射为 jump', () => {
    expect(normalizeAction('cheer')).toBe('jump')
    expect(normalizeAction('evolve')).toBe('evolve')
    const machine = new PetStateMachine({ clock: new FakeClock() })
    machine.trigger('cheer')
    expect(machine.snapshot.action).toBe('jump')
  })

  it('dispose 后不再触发与回调', () => {
    const clock = new FakeClock()
    let calls = 0
    const machine = new PetStateMachine({ clock, onChange: () => (calls += 1) })
    machine.trigger('jump')
    machine.dispose()
    const before = calls
    clock.advance(5000)
    expect(calls).toBe(before)
    expect(machine.trigger('jump')).toBe('dropped')
  })
})

describe('粒子对象池与配方', () => {
  it('固定容量复用，超限丢弃，归还后可再用且 generation 递增', () => {
    const pool = new ParticlePool(3)
    const specs = buildParticles('levelup', 'full', 1, 1)
    expect(specs.length).toBe(12)
    expect(pool.spawn(specs)).toBe(3) // 超限丢弃
    expect(pool.activeCount).toBe(3)
    expect(pool.spawn(specs)).toBe(0) // 池满
    const gen = pool.slots[0].generation
    pool.release(0)
    expect(pool.activeCount).toBe(2)
    expect(pool.spawn(specs.slice(0, 1))).toBe(1)
    expect(pool.slots[0].generation).toBe(gen + 1)
    pool.clear()
    expect(pool.activeCount).toBe(0)
    expect(pool.capacity).toBe(3)
  })

  it('质量分级：balanced 粒子减半，smooth 为零', () => {
    expect(particleCount('jump', 'full')).toBe(6)
    expect(particleCount('jump', 'balanced')).toBe(3)
    expect(particleCount('jump', 'smooth')).toBe(0)
    expect(buildParticles('evolve', 'balanced', 1, 1)).toHaveLength(8)
    expect(buildParticles('evolve', 'smooth', 1, 1)).toHaveLength(0)
  })

  it('interact 喷爱心、jump 喷星星、evolve 粒子环绕中心', () => {
    expect(buildParticles('interact', 'full', 7, 1).every((p) => p.kind === 'heart')).toBe(true)
    expect(buildParticles('jump', 'full', 7, 1).some((p) => p.kind === 'star')).toBe(true)
    const ring = buildParticles('evolve', 'full', 7, 1)
    expect(ring).toHaveLength(16)
    for (const p of ring) {
      const dist = Math.hypot(p.x - 100, (p.y - 108) / 0.92)
      expect(dist).toBeGreaterThan(40)
      expect(dist).toBeLessThan(62)
    }
  })

  it('同 seed+nonce 粒子轨迹确定，不同 nonce 不同', () => {
    expect(buildParticles('jump', 'full', 3, 1)).toEqual(buildParticles('jump', 'full', 3, 1))
    expect(buildParticles('jump', 'full', 3, 1)).not.toEqual(buildParticles('jump', 'full', 3, 2))
  })
})
