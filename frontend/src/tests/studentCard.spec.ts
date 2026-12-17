import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import type { Student } from '../api/types'
import StudentCard from '../components/StudentCard.vue'

const student: Student = {
  id: 1,
  class_id: 1,
  name: '林小满',
  student_no: '03',
  seat_no: 3,
  score: 6,
  growth: 64,
  weekly_score: 6,
  level: 4,
  stage: '蜕变',
  pet_state: 'happy',
  state_word: '活力满满',
  mood: 'happy',
  score_percent: 71,
  pet_id: 1,
  pet_name: '跳跳',
  personality_tags: [],
  species: 'cat',
  species_name: '小猫',
  best_level: 4,
  can_switch_pet: false,
  divine_unlocked: false,
  is_present: true,
    group_id: null,
    seat_row: null,
    seat_col: null,
  last_picked_at: null,
  updated_at: '2026-10-25T08:30:00Z',
}

describe('StudentCard', () => {
  it('渲染姓名、积分、阶段徽章', () => {
    const wrapper = mount(StudentCard, { props: { student } })
    expect(wrapper.text()).toContain('林小满')
    expect(wrapper.text()).toContain('64')
    expect(wrapper.text()).toContain('跳跳')
    expect(wrapper.text()).toContain('L4 · 蜕变')
  })

  it('点击 +1/-1 触发原因气泡事件（触屏可达，不再依赖右键）', async () => {
    const wrapper = mount(StudentCard, { props: { student } })
    const buttons = wrapper.findAll('button')
    await buttons[0]?.trigger('click')
    await buttons[1]?.trigger('click')
    expect(wrapper.emitted('reason')).toEqual([[-1], [1]])
  })

  it('出勤开关：点按触发 togglePresent', async () => {
    const wrapper = mount(StudentCard, { props: { student } })
    const presentBtn = wrapper.find('.present-btn')
    expect(presentBtn.text()).toContain('出勤')
    await presentBtn.trigger('click')
    expect(wrapper.emitted('togglePresent')).toBeTruthy()
  })

  it('请假状态：显示休息中且积分按钮禁用', () => {
    const wrapper = mount(StudentCard, { props: { student: { ...student, is_present: false } } })
    expect(wrapper.text()).toContain('休息中')
    expect(wrapper.find('.present-btn').text()).toContain('请假中')
    const scoreBtns = wrapper.findAll('.score-btn')
    expect(scoreBtns.every((b) => (b.element as HTMLButtonElement).disabled)).toBe(true)
  })

  it('点击卡片空白处触发 open', async () => {
    const wrapper = mount(StudentCard, { props: { student } })
    await wrapper.find('article').trigger('click')
    expect(wrapper.emitted('open')).toBeTruthy()
  })
})
