<script setup lang="ts">
import { computed, onMounted, ref, useId } from 'vue'
import { visibleAppearance } from '../appearance'
import { knowledgeLinks } from '../navigation'
import NexioIcon from './NexioIcon.vue'

const props = defineProps<{ position: number; active: boolean; pulling: boolean; selectedIndex: number }>()
const ids = useId()
const thumbWidth = computed(() => props.pulling ? 120 : 114)
const thumbX = computed(() => 4 + 114 * props.position - (thumbWidth.value - 114) / 2)
const map = ref('')
const refraction = computed(() => visibleAppearance.value.material === 'soft' && map.value)
const lensActive = computed(() => props.active && !!refraction.value
  && (props.pulling || Math.abs(props.position - Math.round(props.position)) > .006))

onMounted(() => {
  // Neutral red/green channels indicate zero displacement. The capsule normal
  // pulls the icon layer inward only within the beveled perimeter.
  const canvas = document.createElement('canvas')
  const width = 114, height = 48, radius = height / 2
  canvas.width = width
  canvas.height = height
  const context = canvas.getContext('2d')
  if (!context) return
  const image = context.createImageData(width, height)
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const cx = x + .5 - width / 2
      const cy = y + .5 - height / 2
      const dx = cx - Math.max(-width / 2 + radius, Math.min(width / 2 - radius, cx))
      const length = Math.hypot(dx, cy)
      const distance = radius - length
      const strength = distance >= 0 ? Math.max(0, 1 - distance / 9) ** 1.8 : 0
      const offset = 4 * (y * width + x)
      image.data[offset] = 128 - 115 * strength * dx / Math.max(1, length)
      image.data[offset + 1] = 128 - 115 * strength * cy / Math.max(1, length)
      image.data[offset + 2] = 128
      image.data[offset + 3] = 255
    }
  }
  context.putImageData(image, 0, 0)
  map.value = canvas.toDataURL()
})
</script>

<template>
  <svg class="ka-dock-optics" viewBox="0 0 236 56" preserveAspectRatio="none" aria-hidden="true" focusable="false">
    <defs>
      <g :id="ids + '-icons'">
        <NexioIcon v-for="(link, index) in knowledgeLinks" :key="link.path" :name="link.icon"
          :size="23" :selected="index === selectedIndex" :x="49 + 114 * index" y="7" />
      </g>
      <clipPath :id="ids + '-clip'">
        <rect :x="thumbX" y="4" :width="thumbWidth" height="48" rx="24" />
      </clipPath>
      <mask :id="ids + '-outside'" maskUnits="userSpaceOnUse" x="0" y="0" width="236" height="56">
        <rect width="236" height="56" fill="white" />
        <rect :x="thumbX" y="4" :width="thumbWidth" height="48" rx="24" fill="black" />
      </mask>
      <filter v-if="lensActive" :id="ids + '-lens'" x="0" y="0" width="236" height="56"
        filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB">
        <feImage :href="map" :x="thumbX" y="4" :width="thumbWidth" height="48" preserveAspectRatio="none" result="field" />
        <feDisplacementMap in="SourceGraphic" in2="field" scale="9" xChannelSelector="R" yChannelSelector="G" />
      </filter>
    </defs>
    <use :href="'#' + ids + '-icons'" :mask="lensActive ? 'url(#' + ids + '-outside)' : undefined" />
    <g v-if="lensActive" :clip-path="'url(#' + ids + '-clip)'">
      <use :href="'#' + ids + '-icons'" :filter="'url(#' + ids + '-lens)'" />
    </g>
  </svg>
</template>

