<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { CircleDot, Layers3 } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { useWorkspaceGlass } from '../appearance'
import { releaseTab, springPosition, tabPosition } from '../dockMotion'
import { actionLinks, knowledgeLinks } from '../navigation'
import DockOptics from './DockOptics.vue'
import NexioIcon from './NexioIcon.vue'
import NativeWorkspaceButton from './NativeWorkspaceButton.vue'

const glass = useWorkspaceGlass('dock')
const route = useRoute()
const router = useRouter()
const selected = computed(() => knowledgeLinks.findIndex(link => link.path === route.path))
const lastTab = knowledgeLinks.length - 1
const position = ref(Math.max(0, selected.value))
const pulling = ref(false)
let gesture: {
  id: number
  startX: number
  startPosition: number
  lastX: number
  lastTime: number
  width: number
  velocity: number
  raw: number
} | undefined
let frame = 0
let suppressClick = false
let clickTimer = 0

function settle(to: number, velocity = 0, stiffness = 320) {
  cancelAnimationFrame(frame)
  const from = position.value
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || Math.abs(from - to) < .001) {
    position.value = to
    return
  }
  const start = performance.now()
  function advance(now: number) {
    const elapsed = (now - start) / 1000
    position.value = springPosition(from, to, velocity, elapsed, stiffness)
    if (elapsed < .7 && Math.abs(position.value - to) > .0005) frame = requestAnimationFrame(advance)
    else position.value = to
  }
  frame = requestAnimationFrame(advance)
}

watch(selected, index => {
  if (index >= 0 && !gesture) settle(index)
})

function pointerDown(event: PointerEvent) {
  if (gesture || event.button !== 0 || !event.isPrimary || !matchMedia('(max-width: 730px)').matches) return
  const box = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const startPosition = selected.value < 0 ? (event.clientX < box.left + box.width / 2 ? 0 : lastTab) : position.value
  gesture = {
    id: event.pointerId, startX: event.clientX, startPosition, lastX: event.clientX,
    lastTime: event.timeStamp, width: Math.max(1, (box.width - 8) / knowledgeLinks.length),
    velocity: 0, raw: startPosition,
  }
}

function pointerMove(event: PointerEvent) {
  const drag = gesture
  if (!drag || event.pointerId !== drag.id) return
  const distance = event.clientX - drag.startX
  if (!pulling.value) {
    if (Math.abs(distance) < 6) return
    cancelAnimationFrame(frame)
    pulling.value = true
    ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
  }
  const interval = event.timeStamp - drag.lastTime
  if (interval > 0) {
    const instantaneous = (event.clientX - drag.lastX) / drag.width * 1000 / interval
    drag.velocity = .65 * instantaneous + .35 * drag.velocity
  }
  drag.lastTime = event.timeStamp
  drag.lastX = event.clientX
  drag.raw = drag.startPosition + distance / drag.width
  position.value = tabPosition(drag.raw, lastTab)
}

function pointerEnd(event: PointerEvent) {
  const drag = gesture
  if (!drag || event.pointerId !== drag.id) return
  gesture = undefined
  if (!pulling.value) return
  pulling.value = false
  if (event.type !== 'pointerup') {
    settle(Math.max(0, selected.value))
    return
  }
  const velocity = event.timeStamp - drag.lastTime > 100 ? 0 : drag.velocity
  const target = releaseTab(drag.raw, velocity, lastTab)
  suppressClick = true
  window.clearTimeout(clickTimer)
  clickTimer = window.setTimeout(() => { suppressClick = false }, 0)
  void router.push(knowledgeLinks[target]!.path).then(() => {
    settle(Math.max(0, selected.value), velocity, 300)
  }, () => settle(Math.max(0, selected.value)))
}

function guardClick(event: MouseEvent) {
  if (!suppressClick) return
  event.preventDefault()
  event.stopImmediatePropagation()
}

function moveByKey(event: KeyboardEvent) {
  if (!['ArrowLeft', 'ArrowRight'].includes(event.key) || !matchMedia('(max-width: 730px)').matches) return
  event.preventDefault()
  const index = event.key === 'ArrowLeft' ? 0 : lastTab
  void router.push(knowledgeLinks[index]!.path)
  ;(event.currentTarget as HTMLElement).querySelectorAll('a')[index]?.focus()
}

onBeforeUnmount(() => { cancelAnimationFrame(frame); window.clearTimeout(clickTimer) })
</script>

<template>
  <aside class="ka-sidebar">
    <RouterLink to="/" class="ka-brand" aria-label="Personal OS 首页">
      <span class="ka-brand-mark"><Layers3 :size="21" :stroke-width="1.65" /></span>
      <span><strong>Personal OS</strong><small>个人知识空间</small></span>
    </RouterLink>
    <nav aria-label="主导航">
      <div v-glass="glass" class="ka-nav-group ka-nav-primary ka-workspace-glass"
        :style="{ '--dock-index': position }" :class="{ 'ka-dock-pulling': pulling }"
        @pointerdown="pointerDown" @pointermove="pointerMove" @pointerup="pointerEnd"
        @pointercancel="pointerEnd" @lostpointercapture="pointerEnd" @pointerleave="!pulling && pointerEnd($event)"
        @click.capture="guardClick" @keydown="moveByKey">
        <h2>知识空间</h2>
        <span aria-hidden="true" class="ka-dock-indicator" :class="{ 'ka-dock-idle': selected < 0 && !pulling }"></span>
        <DockOptics :position="position" :active="selected >= 0 || pulling" :pulling="pulling" :selected-index="selected" />
        <RouterLink v-for="item in knowledgeLinks" :key="item.path" :to="item.path" :title="item.title"
          :aria-label="item.title" draggable="false">
          <NexioIcon :name="item.icon" :size="20" :selected="route.path === item.path" />
          <span class="ka-nav-label">{{ item.title }}</span><span class="ka-dock-label">{{ item.short }}</span>
        </RouterLink>
      </div>
      <div class="ka-nav-group ka-nav-actions">
        <h2>行动计划</h2>
        <RouterLink v-for="item in actionLinks" :key="item.path" :to="item.path" :title="item.title">
          <NexioIcon :name="item.icon" :size="19" :selected="route.path === item.path" /><span>{{ item.title }}</span>
        </RouterLink>
      </div>
      <NativeWorkspaceButton />
    </nav>
    <div class="ka-sidebar-foot"><CircleDot :size="15" /><span>本地工作区<small>数据保存在此浏览器</small></span></div>
    <RouterLink v-glass="glass" class="ka-dock-appearance ka-workspace-glass" aria-label="设置"
      to="/settings"><NexioIcon name="settings" :size="27" :selected="route.path === '/settings'" /></RouterLink>
  </aside>
</template>

