<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { rectangleFrame, SurfaceAnimator } from '../surfaceMotion'
const show = defineModel<boolean>('show', { required: true })
defineProps<{ label: string; id: string }>()
const trigger = ref<HTMLElement>()
const surface = ref<HTMLElement>()
const morphing = ref(false)
let animator: SurfaceAnimator | undefined
let motionElement: HTMLElement | undefined
let keyboard = false
let restoreFocus = false
function cancel() { animator?.cancel() }
function resetMotion() { animator?.reset() }
function close(focus = false) { restoreFocus = focus; show.value = false }
function place(el: Element) {
  if (!(el instanceof HTMLElement) || !trigger.value) return
  const rect = trigger.value.getBoundingClientRect()
  const width = Math.min(236, window.innerWidth - 24)
  el.style.width = width + 'px'
  el.style.left = Math.max(12, Math.min(rect.right - width, window.innerWidth - width - 12)) + 'px'
  el.style.top = Math.max(12, rect.top) + 'px'
  el.style.maxHeight = Math.max(80, window.innerHeight - Math.max(12, rect.top) - 12) + 'px'
  morphing.value = true
}
function morph(el: Element, done: () => void, entering: boolean) {
  if (!(el instanceof HTMLElement) || !trigger.value) { done(); return }
  if (motionElement !== el) { animator?.reset(); animator = new SurfaceAnimator(el); motionElement = el }
  animator!.cancel()
  const origin = trigger.value.getBoundingClientRect(), expanded = el.getBoundingClientRect()
  const compact = rectangleFrame(origin, getComputedStyle(trigger.value).borderRadius)
  const full = rectangleFrame(expanded, getComputedStyle(el).borderRadius)
  const content = el.querySelector<HTMLElement>('.ka-origin-content')
  animator!.play(compact, full, entering, content ? [content] : [], done)

}
function entered() {
  resetMotion()
  if (keyboard) surface.value?.querySelector<HTMLElement>('a,button:not([disabled])')?.focus()
  keyboard = false
}
function left() { resetMotion(); morphing.value = false; if (restoreFocus) trigger.value?.focus(); restoreFocus = false }
function key(event: KeyboardEvent) {
  if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close(true); return }
  if (event.key !== 'Tab' || !surface.value) return
  const items = Array.from(surface.value.querySelectorAll<HTMLElement>('a[href],button:not([disabled])'))
  const first = items[0], last = items.at(-1)
  if (event.shiftKey && (document.activeElement === first || document.activeElement === trigger.value)) { event.preventDefault(); last?.focus() }
  else if (!event.shiftKey && (document.activeElement === last || document.activeElement === trigger.value)) { event.preventDefault(); first?.focus() }
}
watch(show, (open, _, cleanup) => {
  if (!open) return
  const resize = () => close(true)
  const scroll = (event: Event) => { if (event.target instanceof Node && !surface.value?.contains(event.target)) close(true) }
  window.addEventListener('keydown', key, true)
  window.addEventListener('resize', resize)
  window.addEventListener('scroll', scroll, true)
  cleanup(() => { window.removeEventListener('keydown', key, true); window.removeEventListener('resize', resize); window.removeEventListener('scroll', scroll, true) })
})
onBeforeUnmount(resetMotion)
</script>

<template>
  <button ref="trigger" class="ka-button ka-chrome-control ka-more-trigger" :class="{ 'ka-origin-hidden': morphing }" :aria-label="label" :aria-expanded="show" :aria-controls="id" @click="show = !show" @keydown.down.prevent="keyboard = true; show = true"><slot name="icon" /></button>
  <Teleport to="body">
    <div v-if="show" class="ka-origin-backdrop" @pointerdown="close(true)" />
    <Transition :css="false" @before-enter="place" @enter="(el, done) => morph(el, done, true)" @leave="(el, done) => morph(el, done, false)" @after-enter="entered" @after-leave="left" @enter-cancelled="cancel" @leave-cancelled="cancel">
      <div v-if="show" :id="id" ref="surface" class="ka-origin-surface" role="dialog" :aria-label="label">
        <div class="ka-origin-content"><header><span>{{ label }}</span><button :aria-label="'收起' + label" @click="close(true)"><slot name="icon" /></button></header><slot /></div>
      </div>
    </Transition>
  </Teleport>
</template>
