import { computed, reactive, ref, watch } from 'vue'
import type { Options } from './softglass/math'
import { defaultWallpaper, isWallpaperId, type WallpaperId } from './wallpapers'

export type Material = 'soft' | 'frosted' | 'solid'
export const themeChoices = [
  {id:'paper',label:'暖白',description:'细网格 · 柔和卡片'},
  {id:'bold',label:'明黄',description:'粗边框 · 硬阴影'},
  {id:'glass',label:'玻璃',description:'壁纸 · 通透磨砂'},
] as const
export type InterfaceTheme = typeof themeChoices[number]['id']
export const isInterfaceTheme = (value: unknown): value is InterfaceTheme => themeChoices.some(theme=>theme.id===value)

export interface Appearance {
  theme: InterfaceTheme
  material: Material
  blur: number
  brightness: number
  progressive: boolean
  wallpaper: WallpaperId
}

const key = 'personal-os-appearance-v1'
const defaults: Appearance = { theme:'paper', material: 'soft', blur: 26, brightness: 82, progressive: true, wallpaper: defaultWallpaper }

function loadAppearance(): Appearance {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? 'null')
    if (!saved || !['soft', 'frosted', 'solid'].includes(saved.material)) return defaults
    const { material, blur, brightness, progressive, wallpaper } = saved as Appearance
    return {
      theme: isInterfaceTheme(saved.theme) ? saved.theme : 'glass',
      material,
      blur: Number.isFinite(blur) ? Math.min(42, Math.max(8, blur)) : defaults.blur,
      brightness: Number.isFinite(brightness) ? Math.min(115, Math.max(55, brightness)) : defaults.brightness,
      progressive: typeof progressive === 'boolean' ? progressive : defaults.progressive,
      wallpaper: isWallpaperId(wallpaper) ? wallpaper : defaultWallpaper,
    }
  } catch {
    return defaults
  }
}

export const appearance = reactive<Appearance>({ ...loadAppearance() })
export const appearanceOpen = ref(false)

export const appearanceDraft = ref<Appearance | null>(null)
export const visibleAppearance = computed(() => appearanceDraft.value ?? appearance)
watch(()=>visibleAppearance.value.theme,theme=>{
  if(typeof document!=='undefined')document.documentElement.dataset.theme=theme
},{immediate:true})

export function useWorkspaceGlass(surface: 'panel' | 'dock') {
  return computed<Options>(() => {
    const { material, blur, brightness, theme } = visibleAppearance.value
    return {
      mode: theme !== 'glass' ? 'NONE' : material === 'soft' ? 'SOFT' : material === 'frosted' ? 'FROSTED' : 'NONE',
      blur, brightness: brightness / 100, workspace: surface,

    }
  })
}
export function applyAppearance(value: Appearance) {
  Object.assign(appearance, value)
  try {
    localStorage.setItem(key, JSON.stringify(value))
    return true
  } catch {
    return false
  }
}

