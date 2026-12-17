# Design

## Visual Theme

阳光教室里的花园工作台。浅薄荷白的工作区 + 深松绿侧栏形成清晰的明暗分区；白色卡片轻浮在带一点绿调的背景上。宠物和奖励色（蜂蜜黄、珊瑚、天蓝）是画面里少而准的亮色。没有米黄纸张、没有点阵噪点、没有玻璃拟态。

## Color

全部以 OKLCH 定义在 `frontend/src/styles/tokens.css`：

- 背景 `--paper` oklch(0.975 0.008 160)，卡片 `--surface` 纯白，下沉面 `--surface-sunken` oklch(0.955 0.012 160)。
- 文字 `--ink` 深松墨 oklch(0.26 0.03 165)；次级 `--ink-soft` oklch(0.43 0.025 165)；弱化 `--ink-faint` oklch(0.50 0.02 165)，仍满足白底 4.5:1。
- 主色 `--moss` oklch(0.47 0.115 155) 叶绿，悬停 `--moss-deep` oklch(0.38 0.095 155)，浅底 `--moss-soft` oklch(0.93 0.045 155)。
- 语义色：`--success` 叶绿，`--warning` oklch(0.55 0.13 65)，`--danger` oklch(0.55 0.19 28)，`--focus` oklch(0.55 0.16 245)。
- 辅助色：`--honey` 蜂蜜黄（荣誉/星星）、`--clay` 陶土（提醒）、`--sky` 天蓝、`--rose`、`--plum`；班级配色继续使用 `CLASS_COLORS` 六色，但只用于图标块、圆点与浅底色，不做卡片顶部色条。
- 侧栏 `--sidebar` oklch(0.27 0.045 162)，文字 `--on-sidebar` / `--on-sidebar-soft`。

## Typography

- 单一中文字体栈 `--font-ui`（MiSans / HarmonyOS Sans SC / Microsoft YaHei UI / PingFang SC / Noto Sans SC），不加载网络字体；`--font-display` 指向同一栈，用 800 字重和字号建立层级。
- 固定字号阶梯：12 / 13 / 14 / 15 / 16 / 18 / 20 / 24 / 28 / 32 / 40 / 64（大屏与仪式用大号）。
- 数字使用 `.num-display`：同一字体 + `font-variant-numeric: tabular-nums`。
- 标题 `text-wrap: balance`，正文限制在 65–75ch。

## Components

- 按钮：`.btn` 白底描边，最小高 52px（`.btn-small` 48px），圆角 12px；`.btn-primary` 叶绿实心；`.btn-danger` 红描边，悬停实心。所有交互有 hover / focus-visible / active / disabled。
- 输入：`.input` / `.select` / `.textarea` 白底 1px 边，聚焦时叶绿描边 + 外环。
- 卡片：白底、1px 浅绿灰描边、圆角 20px、轻绿调阴影；不嵌套卡片。
- 徽章：胶囊形，浅绿底深绿字，12px 700。
- 图标：`AppIcon.vue` 统一 1.8px 线性图标，不再用 emoji 做界面图标（后端返回的事件图标保留在圆角气泡内）。
- 学生卡片：宠物区为淡物种色椭圆舞台；紧凑模式（>18 人）只保留宠物、姓名/出勤胶囊、成长值、44px 加减分按钮；完整模式展示学号、宠物名、阶段、进度条与出勤开关。
- 侧栏：232px 深松绿，当前项为浅色实心圆角块，不用左侧色条。

## Layout

- 应用壳：左侧栏 + 主区；班级课堂、大屏、仪式、周报为全屏 bare 路由。
- 课堂顶栏两行：第一行返回、班级名、搜索、排序、添加学生、退出；第二行视图切换与工具（随机点名、分组、全班表扬、周五仪式、周报、大屏展示）。
- 学生网格由 `computeFitGrid` 计算，课堂区不滚动；紧凑模式保留高度 = 122px，完整模式 = 250px。
- 响应式：<900px 侧栏收窄，<600px 隐藏侧栏并让搜索占满；对话框最大宽 560（宽弹窗 980）。

## Motion

- 交互过渡 150–220ms，缓出曲线 `cubic-bezier(0.22, 1, 0.36, 1)`，无弹跳。
- 宠物动画沿用 `pet.css` 状态机；页面级只保留事件进度条宽度过渡与庆祝/提示淡入。
- 所有动画在 `prefers-reduced-motion: reduce` 与 `:root[data-motion='reduced']` 下停用或退化为淡入。
