import { describe, expect, it } from 'vitest'

import { computeFitGrid } from '../utils/fitGrid'

describe('computeFitGrid 一屏排满', () => {
  it('45 人 @1920×1080 课堂区：一屏放下且宠物可读', () => {
    // 课堂区约 1872×900（扣顶栏与边距）
    const fit = computeFitGrid(45, 1872, 900)
    expect(fit.cols * fit.rows).toBeGreaterThanOrEqual(45)
    expect(fit.petSize).toBeGreaterThanOrEqual(56)
    expect(fit.cellHeight * fit.rows).toBeLessThanOrEqual(900 + 1)
  })

  it('60 人兜底仍一屏放下', () => {
    const fit = computeFitGrid(60, 1872, 900)
    expect(fit.cols * fit.rows).toBeGreaterThanOrEqual(60)
    expect(fit.petSize).toBeGreaterThanOrEqual(40)
  })

  it('小班宠物更大', () => {
    const small = computeFitGrid(12, 1872, 900)
    const big = computeFitGrid(45, 1872, 900)
    expect(small.petSize).toBeGreaterThan(big.petSize)
  })

  it('1366×768 低分屏 45 人仍放得下', () => {
    const fit = computeFitGrid(45, 1318, 620)
    expect(fit.cols * fit.rows).toBeGreaterThanOrEqual(45)
    expect(fit.petSize).toBeGreaterThanOrEqual(40)
  })
})
