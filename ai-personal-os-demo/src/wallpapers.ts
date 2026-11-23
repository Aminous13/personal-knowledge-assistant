import mountain from './assets/mountain-fog.jpg'
import shore from './assets/wall-shore.jpg'
import twilight from './assets/wall-twilight.jpg'
import meadow from './assets/wall-meadow.jpg'
import dunes from './assets/wall-dunes.jpg'

export const wallpapers = {
  mountain: { label: '青蓝山岚', url: mountain, mobileX: 0.33, desktopX: 0.54, desktopY: 0.43, lightSky: false },
  dunes: { label: '暖金沙丘', url: dunes, mobileX: 0.65, desktopX: 0.52, desktopY: 0.51, lightSky: false },
  twilight: { label: '蓝紫暮色', url: twilight, mobileX: 0.45, desktopX: 0.50, desktopY: 0.55, lightSky: false },
  shore: { label: '海岸余晖', url: shore, mobileX: 0.42, desktopX: 0.50, desktopY: 0.52, lightSky: false },
  meadow: { label: '晨雾草甸', url: meadow, mobileX: 0.63, desktopX: 0.50, desktopY: 0.58, lightSky: true },
} as const

export type WallpaperId = keyof typeof wallpapers
export const defaultWallpaper: WallpaperId = 'mountain'
export const wallpaperChoices = Object.keys(wallpapers) as WallpaperId[]

export function isWallpaperId(value: unknown): value is WallpaperId {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(wallpapers, value)
}

