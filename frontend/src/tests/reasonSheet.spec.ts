import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import ReasonSheet from '../components/ReasonSheet.vue'

describe('ReasonSheet 原因气泡', () => {
  it('表扬方向：点原因触发 pick(原因)', async () => {
    const wrapper = mount(ReasonSheet, {
      props: { open: true, direction: 1, studentName: '林小满' },
      attachTo: document.body,
    })
    const buttons = document.body.querySelectorAll('.reason-btn')
    expect(buttons.length).toBeGreaterThan(3)
    ;(buttons[0] as HTMLButtonElement).click()
    const events = wrapper.emitted('pick')
    expect(events).toHaveLength(1)
    expect(typeof events?.[0]?.[0]).toBe('string')
    expect(events?.[0]?.[0]).not.toBe('')
    wrapper.unmount()
  })

  it('提供「直接 +1」跳过原因选项', async () => {
    const wrapper = mount(ReasonSheet, {
      props: { open: true, direction: 1, studentName: '林小满' },
      attachTo: document.body,
    })
    const direct = [...document.body.querySelectorAll('.reason-btn')].find((b) =>
      b.textContent?.includes('直接'),
    ) as HTMLButtonElement
    expect(direct).toBeTruthy()
    direct.click()
    expect(wrapper.emitted('pick')).toEqual([['']])
    wrapper.unmount()
  })

  it('提醒方向显示提醒文案，取消触发 cancel', async () => {
    const wrapper = mount(ReasonSheet, {
      props: { open: true, direction: -1, studentName: '林小满' },
      attachTo: document.body,
    })
    expect(document.body.textContent).toContain('提醒')
    const cancel = document.body.querySelector('.bubble-cancel') as HTMLButtonElement
    cancel.click()
    expect(wrapper.emitted('cancel')).toBeTruthy()
    wrapper.unmount()
  })
})
