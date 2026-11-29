<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { Focus, Palette, X } from 'lucide-vue-next'
import { useMessage } from 'naive-ui'
import { appearance, appearanceOpen, applyAppearance, themeChoices, type Appearance, type Material } from '../appearance'

import { wallpapers, wallpaperChoices } from '../wallpapers'
import { surfaceMotion } from '../surfaceMotion'

const message = useMessage()
const dialog = ref<HTMLDialogElement>()
const draft = defineModel<Appearance | null>('draft', { required: true })
const controls = ref(true)
const closing = ref(false)
let closingAnimation: Animation | undefined
const materials: { value: Material; label: string }[] = [
  { value: 'soft', label: '柔光玻璃' },
  { value: 'frosted', label: '清透磨砂' },
  { value: 'solid', label: '哑光实色' },
]

watch(appearanceOpen, async open => {
  closingAnimation?.cancel()
  closingAnimation = undefined
  if (open) {
    closing.value = false
    draft.value = { ...appearance }
    controls.value = true
    await nextTick()
    if (appearanceOpen.value && !dialog.value?.open) dialog.value?.showModal()
  } else {
    const element = dialog.value
    const finish = () => { element?.close(); draft.value = null; closing.value = false }
    if (!element?.open || matchMedia('(prefers-reduced-motion: reduce)').matches) { finish(); return }
    closing.value = true
    const animation = element.animate([{opacity:1},{opacity:0}],{...surfaceMotion.close,fill:'both'})
    closingAnimation = animation
    animation.finished.then(()=>{
      if (closingAnimation !== animation || appearanceOpen.value) return
      finish();animation.cancel();closingAnimation=undefined
    }).catch(()=>{})
  }
})
onBeforeUnmount(()=>{closingAnimation?.cancel();dialog.value?.close()})

function close() { appearanceOpen.value = false }
function apply() {
  if (!draft.value) return
  const saved = applyAppearance({ ...draft.value })
  close()
  if (saved) message.success('外观已应用')
  else message.warning('外观已应用，浏览器无法保存设置')
}
</script>

<template>
  <dialog ref="dialog" class="ka-appearance-dialog" :inert="closing" aria-labelledby="ka-appearance-title"
    @cancel.prevent="close">
    <template v-if="draft">
      <header class="ka-preview-head">
        <button type="button" class="ka-preview-button" @click="close">取消</button>
        <h2 id="ka-appearance-title"><Palette :size="17" /> 外观预览</h2>
        <button type="button" class="ka-preview-button ka-preview-apply" @click="apply">应用</button>
      </header>
      <div class="ka-window-hole" aria-hidden="true"></div>
      <div class="ka-preview-tail">
        <section v-if="controls" class="ka-preview-controls" aria-label="外观设置">
          <div class="ka-preview-themes" role="group" aria-label="预览界面主题"><button v-for="theme in themeChoices" :key="theme.id" type="button" :aria-pressed="draft.theme===theme.id" @click="draft.theme=theme.id">{{ theme.label }}</button></div>
          <template v-if="draft.theme === 'glass'">
          <div class="ka-wallpaper-choices" role="group" aria-label="选择壁纸">
            <button v-for="id in wallpaperChoices" :key="id" type="button" :aria-pressed="draft.wallpaper === id"
              @click="draft.wallpaper = id">
              <img :src="wallpapers[id].url" alt="" :style="{ objectPosition: 'center ' + wallpapers[id].desktopY * 100 + '%' }" />
              <span>{{ wallpapers[id].label }}</span>
            </button>
          </div>
          <div class="ka-materials" aria-label="材质档位">
            <button v-for="material in materials" :key="material.value" type="button"
              :aria-pressed="draft.material === material.value" @click="draft.material = material.value">{{ material.label }}</button>
          </div>
          <div class="ka-preview-ranges">
            <label>壁纸亮度 <output>{{ draft.brightness }}%</output>
              <input v-model.number="draft.brightness" type="range" min="55" max="115" />
            </label>
            <label>模糊强度 <output>{{ draft.blur }}</output>
              <input v-model.number="draft.blur" type="range" min="8" max="42" :disabled="draft.material === 'solid'" />
            </label>
          </div>
          <label class="ka-preview-check"><input v-model="draft.progressive" type="checkbox" /> 顶栏渐进模糊</label>
          </template>
        </section>
        <div class="ka-preview-dock">
          <button type="button" aria-label="关闭外观" @click="close"><X :size="23" /></button>
          <button type="button" :aria-pressed="controls" :aria-label="controls ? '收起调节工具' : '展开调节工具'"
            @click="controls = !controls"><Focus :size="21" /></button>
        </div>
      </div>
    </template>
  </dialog>
</template>

