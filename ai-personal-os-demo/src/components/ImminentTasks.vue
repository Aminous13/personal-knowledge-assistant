<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { BellRing, Check, ChevronDown } from 'lucide-vue-next'
import { useWorkspaceGlass } from '../appearance'
import { useReminderClock } from '../deadlines'
import { imminentRemaining, preferences } from '../preferences'
import { day } from '../domain'
import { knowledge } from '../knowledge'
import { openTask, store } from '../store'

const now = useReminderClock()
const today = computed(() => day(0, now.value))
const imminent = computed(() => store.tasks.flatMap(task => {
  const remaining = imminentRemaining(task, now.value)
  const id = [task.id, task.date, today.value].join(':')
  return remaining !== null && !knowledge.dismissed.includes(id) ? [{ task, id, remaining }] : []
}).sort((a, b) => a.remaining - b.remaining || ['高', '中', '低'].indexOf(a.task.priority) - ['高', '中', '低'].indexOf(b.task.priority)))
const next = computed(() => imminent.value[0])
const expanded = ref(false)
const bubble = ref<HTMLElement>()
const hovering = ref(false)
const focused = ref(false)
const visible = ref(!document.hidden)
const reducedMotion = ref(true)
let motionPreference: MediaQueryList | undefined
const waveFrames: Keyframe[] = Array.from({ length: 33 }, (_, index) => {
  const phase = index / 32 * Math.PI * 2
  const drift = Math.sin(phase) * 0.6
  const rise = (1 - Math.cos(phase)) * -1.6
  const tilt = Math.sin(phase) * 0.7
  return { offset: index / 32, transform: `translate3d(${drift}px, ${rise}px, 0) rotate(${tilt}deg)` }
})

function updateVisibility() { visible.value = !document.hidden }
function updateMotionPreference() { reducedMotion.value = motionPreference?.matches ?? true }
function updateFocus(event: FocusEvent) {
  focused.value = event.relatedTarget instanceof Node && bubble.value?.contains(event.relatedTarget) === true
}

onMounted(() => {
  motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)')
  updateMotionPreference()
  motionPreference.addEventListener('change', updateMotionPreference)
  document.addEventListener('visibilitychange', updateVisibility)
})
onUnmounted(() => {
  motionPreference?.removeEventListener('change', updateMotionPreference)
  document.removeEventListener('visibilitychange', updateVisibility)
})

watch([() => next.value?.id, expanded, hovering, focused, visible, reducedMotion, () => preferences.bubbleMotion], (_, __, onCleanup) => {
  if (!next.value || expanded.value || hovering.value || focused.value || !visible.value || reducedMotion.value || !preferences.bubbleMotion) return
  let animation: Animation | undefined
  const timer = setTimeout(() => {
    if (!bubble.value) return
    animation = bubble.value.animate(waveFrames, { duration: 6800, iterations: Infinity, easing: 'linear' })
  }, 480)
  onCleanup(() => {
    clearTimeout(timer)
    animation?.cancel()
  })
}, { flush: 'post' })

watch(next, task => { if (!task) expanded.value = false })
const glass = useWorkspaceGlass('panel')

function timeLeft(milliseconds: number) {
  const minutes = Math.ceil(milliseconds / 60_000)
  return minutes > 60 ? `剩余 ${Math.ceil(minutes / 60)} 小时` : `剩余 ${minutes} 分钟`
}

function dismiss(id: string) {
  knowledge.dismissed = [...knowledge.dismissed.filter(key => key.endsWith(today.value)), id]
}
</script>

<template>
  <Transition name="ka-imminent" appear>
    <aside v-if="next" ref="bubble" v-glass="glass" class="ka-panel ka-workspace-glass ka-imminent-card"
      :class="{ 'is-expanded': expanded }" aria-label="即将到期的任务" @keydown.esc="expanded = false"
      @pointerenter="hovering = $event.pointerType === 'mouse'" @pointerleave="hovering = false"
      @focusin="focused = true" @focusout="updateFocus">
      <button class="ka-imminent-toggle" :aria-expanded="expanded" aria-controls="imminent-task-list"
        :aria-label="expanded ? '收起临期任务' : '展开临期任务：' + next.task.title"
        @click="expanded = !expanded">
        <span class="ka-imminent-bell"><BellRing :size="15" aria-hidden="true" /></span>
        <span class="ka-imminent-task">
          <strong>{{ expanded ? '即将到期' : next.task.title }}</strong>
          <small>{{ timeLeft(next.remaining) }}</small>
        </span>
        <span v-if="imminent.length > 1" class="ka-imminent-count">{{ expanded ? imminent.length + ' 项' : '+' + (imminent.length - 1) }}</span>
        <ChevronDown class="ka-imminent-chevron" :size="14" aria-hidden="true" />
      </button>
      <div id="imminent-task-list" class="ka-imminent-expand" :inert="!expanded">
        <div class="ka-imminent-expand-inner">
          <ul class="ka-imminent-details">
            <li v-for="{ task, id, remaining } in imminent.slice(0, 3)" :key="id">
              <button class="ka-imminent-detail" @click="openTask(task.id)">
                <strong>{{ task.title }}</strong>
                <small>{{ timeLeft(remaining) }} · {{ task.date.slice(5).replace('-', '/') }} {{ task.dueTime || '24:00' }}</small>
              </button>
              <button class="ka-icon-button ka-imminent-dismiss" :aria-label="'今天已读：' + task.title"
                title="今天已读" @click="dismiss(id)"><Check :size="14" /></button>
            </li>
          </ul>
          <RouterLink class="ka-imminent-all" to="/tasks">全部 {{ imminent.length }} 项临期任务</RouterLink>
        </div>
      </div>
    </aside>
  </Transition>
</template>
