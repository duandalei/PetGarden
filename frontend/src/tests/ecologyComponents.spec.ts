import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import type { EcologyData, Student } from '../api/types'
import GroupManager from '../components/GroupManager.vue'
import SeatMap from '../components/SeatMap.vue'

function student(id: number, name: string, extra: Partial<Student> = {}): Student {
  return {
    id, class_id: 1, name, student_no: null, seat_no: id, score: 0, growth: 0,
    weekly_score: 0, level: 1, stage: '幼年期', pet_state: 'idle', state_word: '悠闲',
    mood: 'neutral', score_percent: 0, pet_id: id, pet_name: '', personality_tags: [],
    species: 'cat', species_name: '小猫', best_level: 1, can_switch_pet: false,
    divine_unlocked: false, is_present: true, group_id: null, seat_row: null,
    seat_col: null, last_picked_at: null, updated_at: '2026-12-17T00:00:00Z', ...extra,
  }
}

const ecology: EcologyData = {
  groups: [{
    id: 1, class_id: 1, name: '彩虹组', color: '#e07a5f', sort_order: 0,
    member_ids: [1], stage: 1, stage_name: '小窝', stage_progress: 0.5, reached: false,
  }],
  weekly_event: {
    week_start: '2026-12-14', template_id: 'reading_flowers', name: '朗读花开', icon: '🌸',
    goal_text: '一起朗读', element: 'flowers', disabled: false, swaps_left: 2,
    completed: false, progress_ratio: 0.5, current: 1, target: 2, remaining: 1,
    parts: [], student_count: 2,
  },
  garden_elements: [{ key: 'flowers', level: 1 }],
}

describe('P2 生态组件', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('GroupManager 显示小组与未分组学生', () => {
    const wrapper = mount(GroupManager, {
      props: {
        open: true, classId: 1, ecology,
        students: [student(1, '甲', { group_id: 1 }), student(2, '乙')],
      },
      global: { stubs: { teleport: true } },
    })
    expect((wrapper.find('.group-name').element as HTMLInputElement).value).toBe('彩虹组')
    expect(wrapper.text()).toContain('未分组（1）')
    expect(wrapper.text()).toContain('自动分组')
  })

  it('SeatMap 按坐标渲染学生与讲台', () => {
    const wrapper = mount(SeatMap, {
      props: {
        classId: 1, editable: true,
        students: [student(1, '甲', { seat_row: 1, seat_col: 2 }), student(2, '乙')],
      },
    })
    expect(wrapper.text()).toContain('甲')
    expect(wrapper.text()).toContain('未入座')
    expect(wrapper.text()).toContain('讲 台')
  })
})
