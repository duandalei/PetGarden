import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'

import PetSprite from '../components/pets/PetSprite.vue'
import type { PetLevel, PetMood, PetState, SpeciesId } from '../components/pets/types'
import { SPECIES_VISUALS } from '../components/pets/visuals'

const SPECIES: SpeciesId[] = ['cat', 'dog', 'rabbit', 'panda', 'fox', 'dragon']
const LEVELS: PetLevel[] = [1, 2, 3, 4, 5]
const MOODS: PetMood[] = ['happy', 'neutral', 'sad']

describe('PetSprite', () => {
  it('6 物种 × 5 等级 × 3 心情都能渲染 <svg>，且不含 <img>', () => {
    for (const species of SPECIES) {
      for (const level of LEVELS) {
        for (const mood of MOODS) {
          const wrapper = mount(PetSprite, {
            props: { species, level, mood, seed: 1 },
          })
          const svg = wrapper.find('svg')
          expect(svg.exists(), `${species} L${level} ${mood}`).toBe(true)
          expect(wrapper.find('img').exists()).toBe(false)
          expect(wrapper.html()).not.toContain('<img')
          expect(wrapper.html()).not.toContain('<image')
          wrapper.unmount()
        }
      }
    }
  })

  it('decorative=true 时 aria-hidden，否则 role=img 带标签', () => {
    const deco = mount(PetSprite, {
      props: { species: 'cat', level: 1, mood: 'happy', seed: 1, decorative: true },
    })
    expect(deco.find('svg').attributes('aria-hidden')).toBe('true')

    const named = mount(PetSprite, {
      props: { species: 'cat', level: 3, mood: 'happy', seed: 1 },
    })
    const svg = named.find('svg')
    expect(svg.attributes('role')).toBe('img')
    expect(svg.attributes('aria-label')).toContain('小猫')
    expect(svg.attributes('aria-label')).toContain('3')
  })

  it('L4/L5 渲染光环，L5 渲染粒子与皇冠', () => {
    const l3 = mount(PetSprite, { props: { species: 'fox', level: 3, mood: 'neutral', seed: 1 } })
    expect(l3.find('.pet-aura').exists()).toBe(false)
    const l5 = mount(PetSprite, { props: { species: 'fox', level: 5, mood: 'happy', seed: 1 } })
    expect(l5.find('.pet-aura').exists()).toBe(true)
    expect(l5.findAll('.pet-particle').length).toBe(8)
  })

  it('reaction nonce 变化时添加反应类', async () => {
    const wrapper = mount(PetSprite, {
      props: { species: 'cat', level: 1, mood: 'neutral', seed: 1 },
    })
    await wrapper.setProps({ reaction: { type: 'cheer', nonce: 1 } })
    expect(wrapper.find('.reaction-cheer').exists()).toBe(true)
  })

  it('相位抖动变量写入根节点样式', () => {
    const wrapper = mount(PetSprite, { props: { species: 'cat', level: 1, mood: 'neutral', seed: 42 } })
    const style = wrapper.find('.pet-root').attributes('style') ?? ''
    expect(style).toContain('--blink-duration')
    expect(style).toContain('--sway-delay')
  })

  it('物种配色来自 visuals', () => {
    for (const species of SPECIES) {
      expect(SPECIES_VISUALS[species].body).toMatch(/^#/)
      expect(SPECIES_VISUALS[species].name).toBeTruthy()
    }
  })
})
describe('PetSprite 状态与物种签名', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('五种基础状态都有 state-* 类与对应表情，物种有 species-* 类', () => {
    const states: PetState[] = ['idle', 'curious', 'happy', 'sleepy', 'sad']
    for (const state of states) {
      const wrapper = mount(PetSprite, {
        props: { species: 'fox', level: 2, state, seed: 1 },
      })
      expect(wrapper.find(`.pet-root.state-${state}`).exists(), state).toBe(true)
      expect(wrapper.find('.pet-root.species-fox').exists()).toBe(true)
      expect(wrapper.find(`.pet-face.face-${state}`).exists()).toBe(true)
      wrapper.unmount()
    }
  })

  it('不传 state/mood 默认 idle；mood 旧三态映射且 state 优先', () => {
    const plain = mount(PetSprite, { props: { species: 'cat', level: 1, seed: 1 } })
    expect(plain.find('.state-idle').exists()).toBe(true)

    const moodHappy = mount(PetSprite, {
      props: { species: 'cat', level: 1, mood: 'happy', seed: 1 },
    })
    expect(moodHappy.find('.state-happy').exists()).toBe(true)

    const both = mount(PetSprite, {
      props: { species: 'cat', level: 1, mood: 'happy', state: 'sleepy', seed: 1 },
    })
    expect(both.find('.state-sleepy').exists()).toBe(true)
    expect(both.find('.state-happy').exists()).toBe(false)
    expect(both.find('svg').attributes('aria-label')).toContain('困了')
  })

  it('sleepy 闭眼并冒 Zzz，happy 笑眼，curious 有眉毛', () => {
    const sleepy = mount(PetSprite, {
      props: { species: 'panda', level: 1, state: 'sleepy', seed: 1 },
    })
    expect(sleepy.find('.pet-eyes-closed').exists()).toBe(true)
    expect(sleepy.findAll('.fx-zzz')).toHaveLength(3)

    const happy = mount(PetSprite, {
      props: { species: 'dog', level: 1, state: 'happy', seed: 1 },
    })
    expect(happy.find('.pet-eyes-happy').exists()).toBe(true)
    expect(happy.findAll('.fx-zzz')).toHaveLength(0)

    const curious = mount(PetSprite, {
      props: { species: 'rabbit', level: 1, state: 'curious', seed: 1 },
    })
    expect(curious.find('.pet-brows').exists()).toBe(true)
  })

  it('每物种有独立左右爪节点，青龙有左右翼，影子在动作层之外', () => {
    for (const species of SPECIES) {
      const wrapper = mount(PetSprite, {
        props: { species, level: 3, state: 'idle', seed: 1 },
      })
      expect(wrapper.find('.pet-paw-l').exists(), species).toBe(true)
      expect(wrapper.find('.pet-paw-r').exists(), species).toBe(true)
      expect(wrapper.find('.pet-action .pet-shadow').exists(), species).toBe(false)
      expect(wrapper.find('.pet-root > .pet-shadow').exists(), species).toBe(true)
      expect(wrapper.find('.pet-action').exists(), species).toBe(true)
      wrapper.unmount()
    }
    const dragon = mount(PetSprite, {
      props: { species: 'dragon', level: 5, state: 'idle', seed: 1 },
    })
    expect(dragon.find('.pet-wing-l').exists()).toBe(true)
    expect(dragon.find('.pet-wing-r').exists()).toBe(true)
  })

  it('fx-back 含光柱/光环/进化光圈节点', () => {
    const wrapper = mount(PetSprite, {
      props: { species: 'cat', level: 1, state: 'idle', seed: 1 },
    })
    expect(wrapper.find('.fx-back .fx-pillar').exists()).toBe(true)
    expect(wrapper.find('.fx-back .fx-halo-ring').exists()).toBe(true)
    expect(wrapper.find('.fx-back .fx-evolve-ring.evolve-burst').exists()).toBe(true)
    expect(wrapper.find('.fx-front').exists()).toBe(true)
  })
})

describe('PetSprite 动作层与质量分级', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('jump 动作加 anim-jump 并喷 6 颗星星粒子，播完移除', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PetSprite, {
      props: { species: 'cat', level: 1, state: 'idle', seed: 1 },
    })
    await wrapper.setProps({ reaction: { type: 'jump', nonce: 1 } })
    await nextTick()
    expect(wrapper.find('.pet-root.anim-jump').exists()).toBe(true)
    expect(wrapper.findAll('.fx-particle.is-active')).toHaveLength(6)
    vi.advanceTimersByTime(900)
    await nextTick()
    expect(wrapper.find('.anim-jump').exists()).toBe(false)
    expect(wrapper.find('.state-idle').exists()).toBe(true)
  })

  it('低优先级动作排队：evolve 播完后 comfort 自动播放', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PetSprite, {
      props: { species: 'dog', level: 2, state: 'happy', seed: 1 },
    })
    await wrapper.setProps({ reaction: { type: 'evolve', nonce: 1 } })
    await wrapper.setProps({ reaction: { type: 'comfort', nonce: 2 } })
    await nextTick()
    expect(wrapper.find('.anim-evolve').exists()).toBe(true)
    expect(wrapper.find('.anim-comfort').exists()).toBe(false)
    vi.advanceTimersByTime(1800)
    await nextTick()
    expect(wrapper.find('.anim-comfort').exists()).toBe(true)
    vi.advanceTimersByTime(900)
    await nextTick()
    expect(wrapper.find('.anim-comfort').exists()).toBe(false)
  })

  it('高优先级打断：comfort 中触发 levelup 立即切换', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PetSprite, {
      props: { species: 'fox', level: 2, state: 'idle', seed: 1 },
    })
    await wrapper.setProps({ reaction: { type: 'comfort', nonce: 1 } })
    await nextTick()
    expect(wrapper.find('.anim-comfort').exists()).toBe(true)
    vi.advanceTimersByTime(200)
    await wrapper.setProps({ reaction: { type: 'levelup', nonce: 2 } })
    await nextTick()
    expect(wrapper.find('.anim-levelup').exists()).toBe(true)
    expect(wrapper.find('.anim-comfort').exists()).toBe(false)
  })

  it('balanced 粒子减半，smooth 无粒子槽位且 sleepy 无 Zzz', async () => {
    vi.useFakeTimers()
    const balanced = mount(PetSprite, {
      props: { species: 'cat', level: 1, state: 'idle', seed: 1, quality: 'balanced' },
    })
    await balanced.setProps({ reaction: { type: 'jump', nonce: 1 } })
    await nextTick()
    expect(balanced.find('.quality-balanced').exists()).toBe(true)
    expect(balanced.findAll('.fx-particle.is-active')).toHaveLength(3)
    expect(balanced.findAll('.fx-slot')).toHaveLength(12)

    const smooth = mount(PetSprite, {
      props: { species: 'cat', level: 5, state: 'sleepy', seed: 1, quality: 'smooth' },
    })
    await smooth.setProps({ reaction: { type: 'evolve', nonce: 1 } })
    await nextTick()
    expect(smooth.find('.quality-smooth').exists()).toBe(true)
    expect(smooth.find('.anim-evolve').exists()).toBe(true)
    expect(smooth.findAll('.fx-slot')).toHaveLength(0)
    expect(smooth.findAll('.fx-particle.is-active')).toHaveLength(0)
    expect(smooth.findAll('.fx-zzz')).toHaveLength(0)
  })

  it('full 档粒子池固定 24 槽位，interact 喷爱心', async () => {
    vi.useFakeTimers()
    const wrapper = mount(PetSprite, {
      props: { species: 'rabbit', level: 1, state: 'curious', seed: 5 },
    })
    expect(wrapper.findAll('.fx-slot')).toHaveLength(24)
    await wrapper.setProps({ reaction: { type: 'interact', nonce: 1 } })
    await nextTick()
    expect(wrapper.find('.anim-interact').exists()).toBe(true)
    expect(wrapper.findAll('.fx-kind-heart.is-active')).toHaveLength(5)
    expect(wrapper.findAll('.fx-slot')).toHaveLength(24)
  })
})
