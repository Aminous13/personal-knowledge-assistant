import { computed, reactive, ref } from 'vue'
import type { Options } from './softglass/math'
import { defaultWallpaper, isWallpaperId, type WallpaperId } from './wallpapers'

export type Material = 'soft' | 'frosted' | 'solid'

export interface Appearance {
  material: Material
  blur: number
  brightness: number
  progressive: boolean
  wallpaper: WallpaperId
}

const key = 'personal-os-appearance-v1'
const defaults: Appearance = { material: 'soft', blur: 26, brightness: 82, progressive: true, wallpaper: defaultWallpaper }

function loadAppearance(): Appearance {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? 'null')
    if (!saved || !['soft', 'frosted', 'solid'].includes(saved.material)) return defaults
    const { material, blur, brightness, progressive, wallpaper } = saved as Appearance
    return {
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

export function useWorkspaceGlass(surface: 'panel' | 'dock') {
  return computed<Options>(() => {
    const { material, blur, brightness } = visibleAppearance.value
    return {
      mode: material === 'soft' ? 'SOFT' : material === 'frosted' ? 'FROSTED' : 'NONE',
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

