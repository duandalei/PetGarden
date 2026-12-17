// @ts-expect-error app tsconfig 未包含 node 类型；测试运行时为 Node，可直接读 CSS 源文件断言
import { readFileSync } from 'node:fs'

import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'

import CelebrationOverlay from '../components/CelebrationOverlay.vue'
import GardenScene from '../components/GardenScene.vue'
import WanderPet from '../components/WanderPet.vue'
import { buildParticles, particleCount } from '../components/pets/fx'
import PetSprite from '../components/pets/PetSprite.vue'

const cwd = (globalThis as { process?: { cwd(): string } }).process?.cwd() ?? ''
const petCss = readFileSync(`${cwd}/src/components/pets/pet.css`, 'utf8')
import { ACTION_DURATIONS, ACTION_PRIORITY, PetStateMachine } from '../components/pets/stateMachine'

afterEach(() => {
  vi.useRealTimers()
  delete document.documentElement.dataset.motion
})

describe('walk 动作（状态机 / fx / CSS）', () => {
  it('优先级低于 jump 高于 interact，时长 1600ms', () => {
    expect(ACTION_PRIORITY.walk).toBeLessThan(ACTION_PRIORITY.jump)
    expect(ACTION_PRIORITY.walk).toBeGreaterThan(ACTION_PRIORITY.interact)
    expect(ACTION_DURATIONS.walk).toBe(1600)
  })

  it('walk 不喷粒子（各质量档均为 0）', () => {
    expect(particleCount('walk', 'full')).toBe(0)
    expect(particleCount('walk', 'balanced')).toBe(0)
    expect(particleCount('walk', 'smooth')).toBe(0)
    expect(buildParticles('walk', 'full', 1, 1)).toHaveLength(0)
  })

  it('jump 打断 walk，walk 打断 interact，播完回基础状态', () => {
    vi.useFakeTimers()
    const machine = new PetStateMachine({ initialState: 'idle' })
    expect(machine.trigger('interact')).toBe('started')
    vi.advanceTimersByTime(400)
    expect(machine.trigger('walk')).toBe('started')
    expect(machine.snapshot.action).toBe('walk')
    vi.advanceTimersByTime(400)
    expect(machine.trigger('jump')).toBe('started')
    expect(machine.snapshot.action).toBe('jump')
    vi.advanceTimersByTime(ACTION_DURATIONS.jump)
    expect(machine.snapshot.action).toBeNull()
    expect(machine.snapshot.baseState).toBe('idle')
    machine.dispose()
  })

  it('PetSprite 收到 walk 反应加 anim-walk 类且无粒子，1.6s 后移除', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PetSprite, {
      props: { species: 'cat', level: 2, state: 'idle', seed: 1 },
    })
    await wrapper.setProps({ reaction: { type: 'walk', nonce: 1 } })
    await nextTick()
    expect(wrapper.find('.pet-root.anim-walk').exists()).toBe(true)
    expect(wrapper.findAll('.fx-particle.is-active')).toHaveLength(0)
    vi.advanceTimersByTime(1600)
    await nextTick()
    expect(wrapper.find('.anim-walk').exists()).toBe(false)
  })

  it('pet.css 含 walk 步态与迎新/毕业可复用类及 reduced-motion 终态', () => {
    expect(petCss).toContain('.pet-root.anim-walk .pet-action')
    expect(petCss).toContain('@keyframes walk-paw-l')
    expect(petCss).toContain('@keyframes walk-paw-r')
    expect(petCss).toContain('@keyframes shadow-walk')
    expect(petCss).toContain('.pet-walk-in')
    expect(petCss).toContain('.pet-walk-to-honor')
    expect(petCss).toContain("html[data-motion='reduced'] .pet-walk-to-honor")
  })
})

describe('WanderPet 栖息地走动', () => {
  it('sleepy 不走动：is-resting 且不触发 walk', async () => {
    vi.useFakeTimers()
    const wrapper = mount(WanderPet, {
      props: { species: 'panda', level: 2, state: 'sleepy', seed: 7, size: 100 },
    })
    expect(wrapper.find('.wander-pet.is-resting').exists()).toBe(true)
    vi.advanceTimersByTime(20000)
    await nextTick()
    expect(wrapper.find('.is-walking').exists()).toBe(false)
    expect(wrapper.find('.anim-walk').exists()).toBe(false)
    wrapper.unmount()
  })

  it('非 sleepy 周期走动：位移与 walk 步态同步触发', async () => {
    vi.useFakeTimers()
    const wrapper = mount(WanderPet, {
      props: { species: 'dog', level: 2, state: 'idle', seed: 7, size: 100 },
    })
    // 初始延迟由 seed 决定（<3s），推进足够久必进入一次走动
    let sawWalking = false
    for (let i = 0; i < 40 && !sawWalking; i++) {
      vi.advanceTimersByTime(250)
      await nextTick()
      sawWalking = wrapper.find('.is-walking').exists()
    }
    expect(sawWalking).toBe(true)
    expect(wrapper.find('.anim-walk').exists()).toBe(true)
    const style = wrapper.find('.wander-track').attributes('style') ?? ''
    expect(style).toMatch(/translateX\(-?\d+px\)/)
    expect(style).not.toContain('translateX(0px)')
    wrapper.unmount()
  })

  it('reduced-motion（data-motion）时静止不走动', async () => {
    vi.useFakeTimers()
    document.documentElement.dataset.motion = 'reduced'
    const wrapper = mount(WanderPet, {
      props: { species: 'fox', level: 3, state: 'happy', seed: 3, size: 100 },
    })
    vi.advanceTimersByTime(20000)
    await nextTick()
    expect(wrapper.find('.is-walking').exists()).toBe(false)
    expect(wrapper.find('.anim-walk').exists()).toBe(false)
    wrapper.unmount()
  })

  it('外部 reaction 透传到 PetSprite', async () => {
    const wrapper = mount(WanderPet, {
      props: { species: 'cat', level: 1, state: 'idle', seed: 1, size: 80 },
    })
    await wrapper.setProps({ reaction: { type: 'jump', nonce: 1 } })
    await nextTick()
    expect(wrapper.find('.anim-jump').exists()).toBe(true)
    wrapper.unmount()
  })
})

const ALL_KEYS = [
  'flowers',
  'bridge',
  'star_lamp',
  'rainbow_gate',
  'houses',
  'stone_path',
  'forest',
  'flowerbed',
]

describe('GardenScene 花园场景', () => {
  it('8 种元素 level>=1 全部渲染且带中文 aria-label', () => {
    const wrapper = mount(GardenScene, {
      props: { elements: ALL_KEYS.map((key) => ({ key, level: 1 })) },
    })
    expect(wrapper.findAll('.garden-el')).toHaveLength(8)
    for (const key of ALL_KEYS) {
      const el = wrapper.find(`.garden-el--${key}`)
      expect(el.exists(), key).toBe(true)
      expect(el.attributes('aria-label')).toMatch(/（1级）$/)
    }
    expect(wrapper.find('.garden-el--flowers').attributes('aria-label')).toContain('花丛')
    expect(wrapper.find('.garden-el--rainbow_gate').attributes('aria-label')).toContain('彩虹门')
    expect(wrapper.find('img').exists()).toBe(false)
  })

  it('level>=2 显示增强层，level 1 不显示', () => {
    const l1 = mount(GardenScene, { props: { elements: [{ key: 'bridge', level: 1 }] } })
    expect(l1.find('.garden-el--bridge .garden-el__plus').exists()).toBe(false)

    const l2 = mount(GardenScene, {
      props: {
        elements: ALL_KEYS.map((key) => ({ key, level: 2 })),
      },
    })
    for (const key of ALL_KEYS) {
      expect(l2.find(`.garden-el--${key} .garden-el__plus`).exists(), key).toBe(true)
      expect(l2.find(`.garden-el--${key}`).attributes('aria-label')).toContain('2级')
    }
  })

  it('level 0 与未知 key 不渲染；无元素时显示空地小草', () => {
    const wrapper = mount(GardenScene, {
      props: {
        elements: [
          { key: 'flowers', level: 0 },
          { key: 'unknown_thing', level: 3 },
        ],
      },
    })
    expect(wrapper.findAll('.garden-el')).toHaveLength(0)
    expect(wrapper.find('.is-empty').exists()).toBe(true)
    expect(wrapper.findAll('.garden-empty-grass').length).toBeGreaterThan(0)
    expect(wrapper.find('.garden-sprout').exists()).toBe(true)
  })

  it('compact 加 is-compact 类', () => {
    const wrapper = mount(GardenScene, {
      props: { elements: [{ key: 'forest', level: 1 }], compact: true },
    })
    expect(wrapper.find('.garden-scene.is-compact').exists()).toBe(true)
    expect(wrapper.find('.garden-el--forest').exists()).toBe(true)
    expect(wrapper.find('.garden-empty').exists()).toBe(false)
  })
})

describe('CelebrationOverlay 庆祝覆盖层', () => {
  const pets = [
    { species: 'cat' as const, level: 2 as const, seed: 1, name: '小明' },
    { species: 'dog' as const, level: 3 as const, seed: 2, name: '小红' },
    { species: 'rabbit' as const, level: 1 as const, seed: 3 },
  ]

  it('关闭时不渲染，打开时渲染标题/副标题/宠物/纸屑（≤60）', async () => {
    const wrapper = mount(CelebrationOverlay, {
      props: { open: false, title: '全班达标啦', subtitle: '本周星星满格', pets },
    })
    expect(wrapper.find('.celebration-overlay').exists()).toBe(false)

    await wrapper.setProps({ open: true })
    expect(wrapper.find('.celebration-overlay').exists()).toBe(true)
    expect(wrapper.find('.celebration-title').text()).toBe('全班达标啦')
    expect(wrapper.find('.celebration-subtitle').text()).toBe('本周星星满格')
    expect(wrapper.findAll('.celebration-pet')).toHaveLength(3)
    expect(wrapper.text()).toContain('小明')
    const confetti = wrapper.findAll('.confetti-piece')
    expect(confetti.length).toBeGreaterThan(0)
    expect(confetti.length).toBeLessThanOrEqual(60)
    wrapper.unmount()
  })

  it('点「太棒了」大按钮 emit close', async () => {
    const wrapper = mount(CelebrationOverlay, {
      props: { open: true, title: '小组第一', pets },
    })
    const button = wrapper.find('.celebration-close')
    expect(button.exists()).toBe(true)
    expect(button.text()).toBe('太棒了')
    await button.trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)
    wrapper.unmount()
  })

  it('打开后宠物 stagger 依次跳（第一只先跳）', async () => {
    vi.useFakeTimers()
    const wrapper = mount(CelebrationOverlay, {
      props: { open: false, title: '庆祝', pets },
    })
    await wrapper.setProps({ open: true })
    await nextTick()
    await nextTick()
    vi.advanceTimersByTime(0)
    await nextTick()
    const jumping = wrapper.findAll('.celebration-pet .anim-jump')
    expect(jumping.length).toBe(1)
    vi.advanceTimersByTime(130 * 2)
    await nextTick()
    expect(wrapper.findAll('.celebration-pet .anim-jump').length).toBe(3)
    wrapper.unmount()
  })

  it('reduced-motion 时不触发跳跃', async () => {
    vi.useFakeTimers()
    document.documentElement.dataset.motion = 'reduced'
    const wrapper = mount(CelebrationOverlay, {
      props: { open: true, title: '庆祝', pets },
    })
    await nextTick()
    vi.advanceTimersByTime(3000)
    await nextTick()
    expect(wrapper.findAll('.anim-jump')).toHaveLength(0)
    expect(wrapper.findAll('.celebration-pet')).toHaveLength(3)
    wrapper.unmount()
  })
})
