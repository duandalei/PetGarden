/**
 * 一屏排满布局算法：给定学生数与容器尺寸，搜索列数使宠物格最大，
 * 保证课堂主界面/大屏永不滚动（45 人 @1920×1080 为设计点，60 人兜底）。
 */
export interface FitGrid {
  cols: number
  rows: number
  cellWidth: number
  cellHeight: number
  petSize: number
}

export function computeFitGrid(
  count: number,
  width: number,
  height: number,
  gap = 10,
  reservedHeight = 92, // 卡片内姓名+按钮等非宠物区高度
): FitGrid {
  const n = Math.max(1, count)
  const w = Math.max(320, width)
  const h = Math.max(240, height)
  let best: FitGrid | null = null
  let bestUsable: FitGrid | null = null
  for (let cols = 1; cols <= n; cols++) {
    const rows = Math.ceil(n / cols)
    const cellWidth = (w - gap * (cols - 1)) / cols
    const cellHeight = (h - gap * (rows - 1)) / rows
    const petSize = Math.min(cellWidth - 16, cellHeight - reservedHeight)
    if (petSize <= 0) continue
    const candidate = { cols, rows, cellWidth, cellHeight, petSize: Math.floor(petSize) }
    if (!best || candidate.petSize > best.petSize) best = candidate
    // 优先选择宽度足够放下姓名与按钮、宠物也够大的方案
    if (cellWidth >= 110 && candidate.petSize >= 48) {
      if (!bestUsable || candidate.petSize > bestUsable.petSize) bestUsable = candidate
    }
  }
  const chosen = bestUsable ?? best
  if (!chosen) {
    const cols = Math.ceil(Math.sqrt(n))
    const rows = Math.ceil(n / cols)
    return {
      cols,
      rows,
      cellWidth: w / cols,
      cellHeight: h / rows,
      petSize: 48,
    }
  }
  chosen.petSize = Math.max(40, Math.min(180, chosen.petSize))
  return chosen
}
