<script setup lang="ts">
import { useRouter } from 'vue-router'

import { useClassesStore } from '../stores/classes'
import { classColorHex } from '../utils/constants'
import AppIcon from './AppIcon.vue'

const classesStore = useClassesStore()
const router = useRouter()
</script>

<template>
  <div class="shell">
    <aside class="shell-sidebar">
      <button type="button" class="shell-logo" @click="router.push('/')">
        <span class="logo-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" width="24" height="24">
            <circle cx="16" cy="19" r="9" fill="currentColor" />
            <circle cx="8.5" cy="11" r="3.6" fill="currentColor" />
            <circle cx="23.5" cy="11" r="3.6" fill="currentColor" />
            <circle cx="13" cy="18" r="1.5" fill="#fff" />
            <circle cx="19" cy="18" r="1.5" fill="#fff" />
            <path d="M13.5 22.2 Q16 24.4 18.5 22.2" stroke="#fff" stroke-width="1.6" fill="none" stroke-linecap="round" />
          </svg>
        </span>
        <span class="logo-text">
          <span class="logo-name">PetGarden</span>
          <span class="logo-sub">班级宠物园</span>
        </span>
      </button>

      <nav class="shell-nav" aria-label="主导航">
        <RouterLink to="/" class="shell-link" exact-active-class="is-active">
          <AppIcon name="grid" :size="18" />
          <span>所有班级</span>
        </RouterLink>

        <p v-if="classesStore.classes.length" class="nav-label">我的班级</p>
        <RouterLink
          v-for="c in classesStore.classes"
          :key="c.id"
          :to="`/class/${c.id}`"
          class="shell-link shell-class-link"
          active-class="is-active"
        >
          <span class="class-dot" :style="{ background: classColorHex(c.color) }" aria-hidden="true" />
          <span class="class-name">{{ c.name }}</span>
          <span v-if="c.student_count" class="class-count">{{ c.student_count }}</span>
        </RouterLink>
      </nav>

      <div class="shell-foot">
        <RouterLink to="/settings" class="shell-link" active-class="is-active">
          <AppIcon name="settings" :size="18" />
          <span>设置</span>
        </RouterLink>
        <p class="shell-note">离线运行 · 数据保存在 U 盘</p>
      </div>
    </aside>
    <main class="shell-main">
      <slot />
    </main>
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  min-height: 100vh;
}

.shell-sidebar {
  display: flex;
  flex-direction: column;
  width: 236px;
  flex-shrink: 0;
  padding: 16px 12px 14px;
  background: var(--sidebar);
  color: var(--on-sidebar);
}

.shell-logo {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px 18px;
  border: 0;
  background: transparent;
  color: inherit;
  text-align: left;
}

.logo-mark {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 13px;
  background: var(--moss);
  color: var(--on-sidebar);
  box-shadow: inset 0 1px 0 oklch(1 0 0 / 0.18);
}

.logo-text {
  display: flex;
  flex-direction: column;
  line-height: 1.15;
}

.logo-name {
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.logo-sub {
  margin-top: 2px;
  color: var(--on-sidebar-soft);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
}

.shell-nav {
  display: flex;
  flex-direction: column;
  gap: 3px;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 0 2px;
}

.nav-label {
  margin: 16px 10px 6px;
  color: var(--on-sidebar-soft);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.shell-link {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  padding: 8px 11px;
  border-radius: 11px;
  color: var(--on-sidebar-soft);
  font-size: 14px;
  font-weight: 600;
  text-decoration: none;
  transition: background-color 0.15s var(--ease-out), color 0.15s var(--ease-out);
}

.shell-link:hover {
  background: oklch(1 0 0 / 0.07);
  color: var(--on-sidebar);
}

.shell-link.is-active {
  background: oklch(1 0 0 / 0.13);
  color: var(--on-sidebar);
  font-weight: 700;
}

.shell-class-link {
  padding-left: 14px;
}

.class-dot {
  width: 9px;
  height: 9px;
  flex-shrink: 0;
  border-radius: 50%;
  box-shadow: 0 0 0 2px oklch(1 0 0 / 0.14);
}

.class-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.class-count {
  color: var(--on-sidebar-soft);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.shell-foot {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 2px 0;
  border-top: 1px solid oklch(1 0 0 / 0.1);
}

.shell-note {
  padding: 0 11px;
  color: var(--on-sidebar-soft);
  font-size: 11px;
  line-height: 1.5;
}

.shell-main {
  flex: 1;
  min-width: 0;
}

@media (max-width: 899px) {
  .shell-sidebar {
    width: 196px;
  }
}

@media (max-width: 599px) {
  .shell-sidebar {
    display: none;
  }
}
</style>
