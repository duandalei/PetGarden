<script setup lang="ts">
import { computed, useId } from 'vue'

/**
 * 班级花园场景层：纯内联 SVG（天空/草地 + 8 种可解锁元素），离线零资源。
 *
 * - props.elements：{ key, level }[]，key 取值 flowers / bridge / star_lamp /
 *   rainbow_gate / houses / stone_path / forest / flowerbed（未知 key 忽略）；
 *   level>=1 显示，level>=2 增强（更多花/桥灯/光晕等，带 .garden-el__plus 类）。
 * - 新元素出现（或升级）有生长入场动画（scale/translate，transform-origin 在底部）；
 *   reduced-motion（系统偏好或 :root[data-motion='reduced']）时直接静态呈现。
 * - 无元素时只画空地小草与嫩芽；提示文案由父组件决定，本组件只画场景。
 * - compact：更扁的裁切比例，适合卡片/横幅位。
 * - 每个元素带中文 aria-label（如「花丛（2级）」）。
 *
 * 迎新/毕业编排：宠物层由父组件叠在本场景之上，可配合 pet.css 的
 * .pet-walk-in（从左走入）/ .pet-walk-to-honor（走向右侧荣誉区缩小）类。
 */
export type GardenElementKey =
  | 'flowers'
  | 'bridge'
  | 'star_lamp'
  | 'rainbow_gate'
  | 'houses'
  | 'stone_path'
  | 'forest'
  | 'flowerbed'

const props = withDefaults(
  defineProps<{
    elements: Array<{ key: string; level: number }>
    compact?: boolean
  }>(),
  { compact: false },
)

const ELEMENT_LABELS: Record<GardenElementKey, string> = {
  flowers: '花丛',
  bridge: '小桥',
  star_lamp: '星星灯',
  rainbow_gate: '彩虹门',
  houses: '小屋',
  stone_path: '石子路',
  forest: '小森林',
  flowerbed: '花坛',
}

/** 绘制顺序：远景（森林/小屋/彩虹门）在后，近景（花坛/花丛）在前。 */
const DRAW_ORDER: GardenElementKey[] = [
  'forest',
  'houses',
  'rainbow_gate',
  'star_lamp',
  'bridge',
  'stone_path',
  'flowerbed',
  'flowers',
]

const levelOf = computed(() => {
  const map = new Map<GardenElementKey, number>()
  for (const el of props.elements) {
    if (el.key in ELEMENT_LABELS && el.level >= 1) {
      const key = el.key as GardenElementKey
      map.set(key, Math.max(map.get(key) ?? 0, el.level))
    }
  }
  return map
})

const visible = computed(() =>
  DRAW_ORDER.filter((key) => levelOf.value.has(key)).map((key, index) => ({
    key,
    level: levelOf.value.get(key)!,
    label: `${ELEMENT_LABELS[key]}（${levelOf.value.get(key)!}级）`,
    delay: `${index * 90}ms`,
  })),
)

const isEmpty = computed(() => visible.value.length === 0)

/* 渐变 id 按实例唯一，避免同页多个场景互相串色 */
const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '')
const skyId = `garden-sky-${uid}`
const grassId = `garden-grass-${uid}`
const pondId = `garden-pond-${uid}`

/* 花丛花朵位置（x, y, 颜色）；level>=2 再加一批 */
const FLOWERS_L1 = [
  { x: 96, y: 336, c: '#e58aa5' },
  { x: 150, y: 348, c: '#f2c14e' },
  { x: 262, y: 340, c: '#b48ec7' },
  { x: 318, y: 352, c: '#e58aa5' },
  { x: 492, y: 350, c: '#f2c14e' },
  { x: 548, y: 338, c: '#e58aa5' },
  { x: 664, y: 348, c: '#b48ec7' },
  { x: 716, y: 334, c: '#f2c14e' },
]
const FLOWERS_L2 = [
  { x: 66, y: 350, c: '#f2c14e' },
  { x: 208, y: 344, c: '#e58aa5' },
  { x: 290, y: 330, c: '#f6f0e6' },
  { x: 520, y: 332, c: '#b48ec7' },
  { x: 606, y: 350, c: '#f6f0e6' },
  { x: 748, y: 346, c: '#e58aa5' },
]

/* 石子路石块（由远及近渐大） */
const STONES_L1 = [
  { x: 400, y: 306, rx: 13, ry: 5 },
  { x: 392, y: 320, rx: 16, ry: 6 },
  { x: 408, y: 334, rx: 19, ry: 7 },
  { x: 396, y: 350, rx: 23, ry: 8 },
]
const STONES_L2 = [
  { x: 372, y: 313, rx: 9, ry: 4 },
  { x: 430, y: 327, rx: 10, ry: 4 },
  { x: 366, y: 341, rx: 11, ry: 5 },
  { x: 438, y: 352, rx: 12, ry: 5 },
]

/* 空地小草位置 */
const EMPTY_GRASS = [70, 140, 215, 300, 385, 470, 555, 640, 720]
</script>

<template>
  <div class="garden-scene" :class="{ 'is-compact': compact, 'is-empty': isEmpty }">
    <svg
      class="garden-svg"
      viewBox="0 0 800 360"
      :preserveAspectRatio="compact ? 'xMidYMid slice' : 'xMidYMid meet'"
      role="img"
      aria-label="班级花园"
    >
      <defs>
        <linearGradient :id="skyId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#cfe8ef" />
          <stop offset="70%" stop-color="#f3ecd4" />
          <stop offset="100%" stop-color="#f7ecd2" />
        </linearGradient>
        <linearGradient :id="grassId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#b9d6a4" />
          <stop offset="100%" stop-color="#87b573" />
        </linearGradient>
        <linearGradient :id="pondId" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#a8d2dd" />
          <stop offset="100%" stop-color="#6ba6bc" />
        </linearGradient>
      </defs>

      <!-- 天空 / 太阳 / 云 -->
      <rect x="0" y="0" width="800" height="360" :fill="`url(#${skyId})`" />
      <g class="garden-sun" aria-hidden="true">
        <circle cx="104" cy="56" r="30" fill="#f6cf6b" opacity="0.35" />
        <circle cx="104" cy="56" r="21" fill="#f2c14e" />
      </g>
      <g class="garden-cloud cloud-a" fill="#fffdf7" opacity="0.9" aria-hidden="true">
        <ellipse cx="252" cy="52" rx="42" ry="15" />
        <ellipse cx="282" cy="42" rx="30" ry="14" />
      </g>
      <g class="garden-cloud cloud-b" fill="#fffdf7" opacity="0.8" aria-hidden="true">
        <ellipse cx="596" cy="66" rx="48" ry="16" />
        <ellipse cx="630" cy="55" rx="32" ry="15" />
      </g>

      <!-- 远山与草地 -->
      <path d="M0 214 Q150 168 320 202 T800 196 V360 H0 Z" fill="#a9c795" opacity="0.65" />
      <path d="M0 238 Q220 208 430 230 T800 226 V360 H0 Z" :fill="`url(#${grassId})`" />

      <!-- 空地：小草与嫩芽（提示文案由父组件决定） -->
      <g v-if="isEmpty" class="garden-empty" aria-hidden="true">
        <g v-for="x in EMPTY_GRASS" :key="x" class="garden-empty-grass">
          <path
            :d="`M${x} 332 q-6 -16 -12 -20 M${x} 332 q0 -18 3 -24 M${x} 332 q7 -15 13 -18`"
            fill="none"
            stroke="#5d8a55"
            stroke-width="3"
            stroke-linecap="round"
          />
        </g>
        <g class="garden-sprout">
          <path d="M400 330 v-16" stroke="#4f6f52" stroke-width="3.5" stroke-linecap="round" />
          <path d="M400 318 q-14 -2 -18 -14 q14 0 18 10 Z" fill="#7fae6d" />
          <path d="M400 314 q14 -2 18 -14 q-14 0 -18 10 Z" fill="#93c07e" />
        </g>
      </g>

      <!-- 8 种元素，按远近顺序绘制；key 含 level，升级时重播生长动画 -->
      <template v-for="el in visible" :key="`${el.key}-${el.level}`">
        <!-- 小森林 -->
        <g
          v-if="el.key === 'forest'"
          class="garden-el garden-el--forest"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <g v-for="(t, i) in [
            { x: 52, s: 0.85 },
            { x: 108, s: 1.15 },
            { x: 168, s: 0.95 },
          ]" :key="i" :transform="`translate(${t.x} 244) scale(${t.s})`">
            <rect x="-5" y="-34" width="10" height="34" rx="4" fill="#8a5a3b" />
            <circle cx="0" cy="-58" r="30" fill="#5d8a55" />
            <circle cx="-20" cy="-40" r="20" fill="#6d9c62" />
            <circle cx="20" cy="-40" r="20" fill="#527d4b" />
          </g>
          <g v-if="el.level >= 2" class="garden-el__plus">
            <g v-for="(t, i) in [
              { x: 26, s: 0.7 },
              { x: 205, s: 0.8 },
            ]" :key="i" :transform="`translate(${t.x} 248) scale(${t.s})`">
              <rect x="-5" y="-34" width="10" height="34" rx="4" fill="#8a5a3b" />
              <circle cx="0" cy="-58" r="30" fill="#6d9c62" />
              <circle cx="-20" cy="-40" r="20" fill="#7fae6d" />
              <circle cx="20" cy="-40" r="20" fill="#5d8a55" />
            </g>
            <circle cx="96" cy="196" r="4" fill="#e58aa5" />
            <circle cx="128" cy="178" r="4" fill="#f2c14e" />
            <circle cx="160" cy="204" r="4" fill="#e58aa5" />
          </g>
        </g>

        <!-- 小屋 -->
        <g
          v-else-if="el.key === 'houses'"
          class="garden-el garden-el--houses"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <g transform="translate(648 246)">
            <rect x="-42" y="-52" width="84" height="52" rx="5" fill="#f6e8d2" />
            <path d="M-52 -50 L0 -88 L52 -50 Z" fill="#b85c3e" />
            <rect x="-11" y="-34" width="22" height="34" rx="9" fill="#8a5a3b" />
            <rect x="-34" y="-40" width="15" height="15" rx="3" fill="#a8d2dd" />
            <rect x="19" y="-40" width="15" height="15" rx="3" fill="#a8d2dd" />
          </g>
          <g v-if="el.level >= 2" class="garden-el__plus">
            <g transform="translate(742 250) scale(0.78)">
              <rect x="-42" y="-52" width="84" height="52" rx="5" fill="#f2ddc4" />
              <path d="M-52 -50 L0 -88 L52 -50 Z" fill="#a34f34" />
              <rect x="-11" y="-34" width="22" height="34" rx="9" fill="#7a4c30" />
              <rect x="-34" y="-40" width="15" height="15" rx="3" fill="#f6cf6b" />
              <rect x="19" y="-40" width="15" height="15" rx="3" fill="#f6cf6b" />
            </g>
            <path d="M648 158 v-18" stroke="#8a5a3b" stroke-width="3" stroke-linecap="round" />
            <path d="M648 140 l18 6 -18 6 Z" fill="#e58aa5" />
          </g>
        </g>

        <!-- 彩虹门 -->
        <g
          v-else-if="el.key === 'rainbow_gate'"
          class="garden-el garden-el--rainbow_gate"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <path d="M322 244 A78 78 0 0 1 478 244" fill="none" stroke="#e58aa5" stroke-width="13" />
          <path d="M336 244 A64 64 0 0 1 464 244" fill="none" stroke="#f2c14e" stroke-width="12" />
          <path d="M349 244 A51 51 0 0 1 451 244" fill="none" stroke="#7fae6d" stroke-width="11" />
          <path d="M361 244 A39 39 0 0 1 439 244" fill="none" stroke="#6ba6bc" stroke-width="10" />
          <g fill="#fffdf7">
            <ellipse cx="322" cy="246" rx="26" ry="13" />
            <ellipse cx="478" cy="246" rx="26" ry="13" />
          </g>
          <g v-if="el.level >= 2" class="garden-el__plus">
            <g
              v-for="(s, i) in [
                { x: 356, y: 196 },
                { x: 400, y: 176 },
                { x: 444, y: 196 },
              ]"
              :key="i"
              :transform="`translate(${s.x} ${s.y})`"
            >
              <path
                class="garden-twinkle"
                :style="{ animationDelay: `${i * 0.45}s` }"
                d="M0 -9 L2.6 -2.6 L9 -2.6 L4 1.8 L5.8 8.4 L0 4.6 L-5.8 8.4 L-4 1.8 L-9 -2.6 L-2.6 -2.6 Z"
                fill="#f2c14e"
              />
            </g>
            <path d="M400 158 v-16" stroke="#8a5a3b" stroke-width="3" stroke-linecap="round" />
            <path d="M400 142 l20 7 -20 7 Z" fill="#b45f72" />
          </g>
        </g>

        <!-- 星星灯 -->
        <g
          v-else-if="el.key === 'star_lamp'"
          class="garden-el garden-el--star_lamp"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <g v-for="x in [242, 558]" :key="x" :transform="`translate(${x} 302)`">
            <rect x="-3" y="-78" width="6" height="78" rx="3" fill="#5f665d" />
            <circle class="garden-lamp-glow" cx="0" cy="-92" r="24" fill="#f6cf6b" opacity="0.3" />
            <path
              transform="translate(0 -92)"
              d="M0 -15 L4.4 -4.4 L15 -4.4 L6.6 3 L9.6 14 L0 7.6 L-9.6 14 L-6.6 3 L-15 -4.4 L-4.4 -4.4 Z"
              fill="#f2c14e"
              stroke="#d99b2b"
              stroke-width="1.6"
              stroke-linejoin="round"
            />
          </g>
          <g v-if="el.level >= 2" class="garden-el__plus">
            <g v-for="x in [300, 500]" :key="x" :transform="`translate(${x} 308) scale(0.72)`">
              <rect x="-3" y="-78" width="6" height="78" rx="3" fill="#5f665d" />
              <circle class="garden-lamp-glow" cx="0" cy="-92" r="26" fill="#f6cf6b" opacity="0.38" />
              <path
                transform="translate(0 -92)"
                d="M0 -15 L4.4 -4.4 L15 -4.4 L6.6 3 L9.6 14 L0 7.6 L-9.6 14 L-6.6 3 L-15 -4.4 L-4.4 -4.4 Z"
                fill="#f6cf6b"
                stroke="#d99b2b"
                stroke-width="1.6"
                stroke-linejoin="round"
              />
            </g>
          </g>
        </g>

        <!-- 小桥（池塘 + 拱桥） -->
        <g
          v-else-if="el.key === 'bridge'"
          class="garden-el garden-el--bridge"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <ellipse cx="400" cy="294" rx="152" ry="27" :fill="`url(#${pondId})`" />
          <path
            class="garden-water-shimmer"
            d="M292 296 q18 -6 36 0 M452 302 q18 -6 36 0"
            fill="none"
            stroke="#eaf6f8"
            stroke-width="3.5"
            stroke-linecap="round"
          />
          <path d="M312 288 Q400 244 488 288 L488 300 Q400 262 312 300 Z" fill="#c98a5a" />
          <path d="M312 288 Q400 244 488 288" fill="none" stroke="#a96f42" stroke-width="5" />
          <g stroke="#8a5a3b" stroke-width="4" stroke-linecap="round">
            <path d="M336 276 v-16 M376 262 v-16 M424 262 v-16 M464 276 v-16" />
          </g>
          <path d="M328 262 Q400 224 472 262" fill="none" stroke="#a96f42" stroke-width="5" stroke-linecap="round" />
          <g v-if="el.level >= 2" class="garden-el__plus">
            <g v-for="x in [336, 464]" :key="x" :transform="`translate(${x} 252)`">
              <circle class="garden-lamp-glow" cx="0" cy="0" r="15" fill="#f6cf6b" opacity="0.4" />
              <rect x="-6" y="-8" width="12" height="16" rx="5" fill="#e58aa5" />
              <path d="M-6 -2 h12 M-6 3 h12" stroke="#c96a87" stroke-width="2" />
            </g>
            <path
              class="garden-water-shimmer"
              d="M352 308 q16 -5 32 0"
              fill="none"
              stroke="#eaf6f8"
              stroke-width="3"
              stroke-linecap="round"
            />
          </g>
        </g>

        <!-- 石子路 -->
        <g
          v-else-if="el.key === 'stone_path'"
          class="garden-el garden-el--stone_path"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <ellipse
            v-for="(s, i) in STONES_L1"
            :key="i"
            :cx="s.x"
            :cy="s.y"
            :rx="s.rx"
            :ry="s.ry"
            fill="#d8cfc0"
            stroke="#b8ab94"
            stroke-width="1.6"
          />
          <g v-if="el.level >= 2" class="garden-el__plus">
            <ellipse
              v-for="(s, i) in STONES_L2"
              :key="i"
              :cx="s.x"
              :cy="s.y"
              :rx="s.rx"
              :ry="s.ry"
              fill="#cfc3ae"
              stroke="#b8ab94"
              stroke-width="1.4"
            />
            <circle cx="386" cy="318" r="2.6" fill="#7fae6d" />
            <circle cx="416" cy="332" r="2.6" fill="#7fae6d" />
            <circle cx="390" cy="348" r="2.6" fill="#7fae6d" />
          </g>
        </g>

        <!-- 花坛 -->
        <g
          v-else-if="el.key === 'flowerbed'"
          class="garden-el garden-el--flowerbed"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <g v-for="cx in [138, 662]" :key="cx">
            <ellipse :cx="cx" cy="326" rx="92" ry="20" fill="#8a5a3b" />
            <ellipse :cx="cx" cy="321" rx="92" ry="19" fill="#a06a44" />
            <g v-for="(f, i) in [
              { dx: -58, c: '#e58aa5' },
              { dx: -30, c: '#f2c14e' },
              { dx: 0, c: '#b48ec7' },
              { dx: 30, c: '#e58aa5' },
              { dx: 58, c: '#f6f0e6' },
            ]" :key="i" :transform="`translate(${cx + f.dx} 316)`">
              <path d="M0 6 v-12" stroke="#4f6f52" stroke-width="3" stroke-linecap="round" />
              <circle cx="0" cy="-12" r="7" :fill="f.c" />
              <circle cx="0" cy="-12" r="2.8" fill="#f6cf6b" />
            </g>
          </g>
          <g v-if="el.level >= 2" class="garden-el__plus">
            <g v-for="cx in [138, 662]" :key="cx">
              <g v-for="(f, i) in [
                { dx: -44, c: '#f6f0e6' },
                { dx: -15, c: '#e58aa5' },
                { dx: 15, c: '#f2c14e' },
                { dx: 44, c: '#b48ec7' },
              ]" :key="i" :transform="`translate(${cx + f.dx} 308)`">
                <path d="M0 8 v-16" stroke="#4f6f52" stroke-width="3" stroke-linecap="round" />
                <path d="M-6 -16 q6 -9 12 0 q-1 9 -6 9 q-5 0 -6 -9 Z" :fill="f.c" />
              </g>
              <g stroke="#c98a5a" stroke-width="4" stroke-linecap="round">
                <path :d="`M${cx - 88} 338 v-14 M${cx - 44} 342 v-14 M${cx} 344 v-14 M${cx + 44} 342 v-14 M${cx + 88} 338 v-14`" />
              </g>
            </g>
          </g>
        </g>

        <!-- 花丛 -->
        <g
          v-else-if="el.key === 'flowers'"
          class="garden-el garden-el--flowers"
          :class="`level-${el.level}`"
          role="img"
          :aria-label="el.label"
          :style="{ animationDelay: el.delay }"
        >
          <g v-for="(f, i) in FLOWERS_L1" :key="i" :transform="`translate(${f.x} ${f.y})`">
            <path d="M0 8 v-14 M0 2 q-8 -2 -10 -9 M0 0 q8 -2 10 -9" fill="none" stroke="#4f6f52" stroke-width="2.8" stroke-linecap="round" />
            <g :fill="f.c">
              <circle cx="0" cy="-20" r="5" />
              <circle cx="-6" cy="-15" r="5" />
              <circle cx="6" cy="-15" r="5" />
              <circle cx="-4" cy="-9" r="5" />
              <circle cx="4" cy="-9" r="5" />
            </g>
            <circle cx="0" cy="-14" r="3.4" fill="#f6cf6b" />
          </g>
          <g v-if="el.level >= 2" class="garden-el__plus">
            <g v-for="(f, i) in FLOWERS_L2" :key="i" :transform="`translate(${f.x} ${f.y}) scale(0.85)`">
              <path d="M0 8 v-14" stroke="#4f6f52" stroke-width="2.8" stroke-linecap="round" />
              <g :fill="f.c">
                <circle cx="0" cy="-20" r="5" />
                <circle cx="-6" cy="-15" r="5" />
                <circle cx="6" cy="-15" r="5" />
                <circle cx="-4" cy="-9" r="5" />
                <circle cx="4" cy="-9" r="5" />
              </g>
              <circle cx="0" cy="-14" r="3.4" fill="#f6cf6b" />
            </g>
            <g transform="translate(272 292)">
              <g class="garden-butterfly">
                <ellipse cx="-8" cy="0" rx="9" ry="6" fill="#b48ec7" transform="rotate(-24)" />
                <ellipse cx="8" cy="0" rx="9" ry="6" fill="#c9a6d9" transform="rotate(24)" />
                <rect x="-1.6" y="-7" width="3.2" height="14" rx="1.6" fill="#5f4a66" />
              </g>
            </g>
            <g transform="translate(536 284) scale(0.85)">
              <g class="garden-butterfly butterfly-b">
                <ellipse cx="-8" cy="0" rx="9" ry="6" fill="#e58aa5" transform="rotate(-24)" />
                <ellipse cx="8" cy="0" rx="9" ry="6" fill="#f0a8bc" transform="rotate(24)" />
                <rect x="-1.6" y="-7" width="3.2" height="14" rx="1.6" fill="#6e4453" />
              </g>
            </g>
          </g>
        </g>
      </template>
    </svg>
  </div>
</template>

<style scoped>
.garden-scene {
  width: 100%;
  overflow: hidden;
  border-radius: var(--radius-lg, 24px);
}

.garden-svg {
  display: block;
  width: 100%;
  height: auto;
}

.garden-scene.is-compact .garden-svg {
  height: clamp(120px, 22vw, 200px);
}

/* 生长入场：从地面长出来（只动 transform/opacity），stagger 由内联 delay 控制 */
.garden-el {
  transform-box: fill-box;
  transform-origin: 50% 100%;
  animation: garden-grow 0.9s cubic-bezier(0.22, 0.9, 0.32, 1.18) both;
}

@keyframes garden-grow {
  0% {
    opacity: 0;
    transform: translateY(14px) scale(0.55);
  }
  60% {
    opacity: 1;
    transform: translateY(-3px) scale(1.04);
  }
  100% {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}

.garden-cloud {
  animation: garden-cloud-drift 26s ease-in-out infinite alternate;
}

.cloud-b {
  animation-duration: 34s;
  animation-delay: -12s;
}

@keyframes garden-cloud-drift {
  from {
    transform: translateX(-14px);
  }
  to {
    transform: translateX(18px);
  }
}

.garden-lamp-glow {
  transform-box: fill-box;
  transform-origin: center;
  animation: garden-glow-pulse 2.6s ease-in-out infinite;
}

@keyframes garden-glow-pulse {
  0%,
  100% {
    opacity: 0.22;
    transform: scale(0.92);
  }
  50% {
    opacity: 0.45;
    transform: scale(1.08);
  }
}

.garden-twinkle {
  transform-box: fill-box;
  transform-origin: center;
  animation: garden-twinkle 1.8s ease-in-out infinite;
}

@keyframes garden-twinkle {
  0%,
  100% {
    opacity: 0.55;
    transform: scale(0.8) rotate(0deg);
  }
  50% {
    opacity: 1;
    transform: scale(1.15) rotate(14deg);
  }
}

.garden-water-shimmer {
  animation: garden-shimmer 3.2s ease-in-out infinite;
}

@keyframes garden-shimmer {
  0%,
  100% {
    opacity: 0.35;
    transform: translateX(-4px);
  }
  50% {
    opacity: 0.9;
    transform: translateX(4px);
  }
}

.garden-butterfly {
  animation: garden-butterfly 4.6s ease-in-out infinite;
}

.butterfly-b {
  animation-delay: -2.2s;
}

@keyframes garden-butterfly {
  0%,
  100% {
    transform: translate(0, 0) rotate(-4deg);
  }
  30% {
    transform: translate(10px, -12px) rotate(5deg);
  }
  65% {
    transform: translate(-6px, -18px) rotate(-6deg);
  }
}

/* 减少动效双通道：元素静态呈现，环境动画全关 */
@media (prefers-reduced-motion: reduce) {
  .garden-el,
  .garden-cloud,
  .garden-lamp-glow,
  .garden-twinkle,
  .garden-water-shimmer,
  .garden-butterfly {
    animation: none;
  }
}

:global(:root[data-motion='reduced']) .garden-el,
:global(:root[data-motion='reduced']) .garden-cloud,
:global(:root[data-motion='reduced']) .garden-lamp-glow,
:global(:root[data-motion='reduced']) .garden-twinkle,
:global(:root[data-motion='reduced']) .garden-water-shimmer,
:global(:root[data-motion='reduced']) .garden-butterfly {
  animation: none;
}
</style>
