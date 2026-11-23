// Shared wallpaper textures. The mip pyramid follows SoftGlassBackdrop.kt (Apache-2.0).
import { defaultWallpaper, wallpapers, type WallpaperId } from '../wallpapers'

const cache = new Map<string, { width: number; height: number; levels: HTMLCanvasElement[] }>()
let landscape: HTMLImageElement | undefined
let activeWallpaper = defaultWallpaper
let requestedWallpaper: WallpaperId | undefined
export const scene = { diagnostic: false }

export function setWorkspaceWallpaper(id: WallpaperId) {
  if (id === requestedWallpaper) return
  requestedWallpaper = id
  if (id === activeWallpaper && landscape) return
  const photo = new Image()
  photo.addEventListener('load', () => {
    if (requestedWallpaper !== id) return
    landscape = photo
    activeWallpaper = id
    cache.clear()
    refreshWallpaper()
  }, { once: true })
  photo.addEventListener('error', () => {
    if (requestedWallpaper === id) requestedWallpaper = undefined
  }, { once: true })
  photo.src = wallpapers[id].url
}
function canvas(width: number, height: number) {
  const result = document.createElement('canvas')
  result.width = width
  result.height = height
  return result
}

function paintBase(width: number, height: number, mobile: boolean, workspace: boolean, diagnostic: boolean) {
  const base = canvas(width, height)
  const ctx = base.getContext('2d')!
  const fallback = ctx.createLinearGradient(0, 0, width, height)
  fallback.addColorStop(0, '#19222d')
  fallback.addColorStop(0.52, '#506775')
  fallback.addColorStop(1, '#20282b')
  ctx.fillStyle = fallback
  ctx.fillRect(0, 0, width, height)

  if (!diagnostic && landscape?.naturalWidth) {
    const factor = Math.max(width / landscape.naturalWidth, height / landscape.naturalHeight)
    const drawWidth = landscape.naturalWidth * factor
    const drawHeight = landscape.naturalHeight * factor
    const framing = wallpapers[activeWallpaper]
    const alignmentX = mobile ? framing.mobileX : framing.desktopX
    ctx.drawImage(landscape, (width - drawWidth) * alignmentX, (height - drawHeight) * framing.desktopY, drawWidth, drawHeight)
  }

  if (workspace) {
    const veil = mobile ? ctx.createLinearGradient(0, 0, 0, height) : ctx.createLinearGradient(0, 0, width, 0)
    if (mobile) {
      veil.addColorStop(0, '#131d2699')
      veil.addColorStop(0.22, '#17242bae')
      veil.addColorStop(0.42, '#17242a38')
      veil.addColorStop(1, '#111b207a')
    } else {
      veil.addColorStop(0, '#0b151fcf')
      veil.addColorStop(0.52, '#111d236e')
      veil.addColorStop(1, '#10192128')
    }
    ctx.fillStyle = veil
    ctx.fillRect(0, 0, width, height)
    if (wallpapers[activeWallpaper].lightSky) {
      const shade = ctx.createLinearGradient(0, 0, 0, height)
      shade.addColorStop(0, '#12171955')
      shade.addColorStop(0.34, '#12171950')
      shade.addColorStop(0.61, '#12171900')
      ctx.fillStyle = shade
      ctx.fillRect(0, 0, width, height)
    }
  } else {
    ctx.fillStyle = 'rgba(0, 0, 0, 0.26)'
    ctx.fillRect(0, 0, width, height)
  }

  if (diagnostic) {
    ctx.strokeStyle = '#52657b'
    ctx.lineWidth = 1
    ctx.beginPath()
    for (let x = 0; x < width; x += 24) { ctx.moveTo(x, 0); ctx.lineTo(x, height) }
    for (let y = 0; y < height; y += 24) { ctx.moveTo(0, y); ctx.lineTo(width, y) }
    ctx.stroke()
    ctx.fillStyle = '#ba7660'
    ctx.fillRect(width * 0.30, 0, width * 0.20, height)
  }
  return base
}

function smaller(source: HTMLCanvasElement) {
  const sw = source.width
  const sh = source.height
  const pixels = source.getContext('2d')!.getImageData(0, 0, sw, sh).data
  const result = canvas(Math.max(1, sw >> 1), Math.max(1, sh >> 1))
  const { width, height } = result
  const ctx = result.getContext('2d')!
  const frame = ctx.createImageData(width, height)
  let averaged = frame.data
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      for (let channel = 0; channel < 4; channel++) {
        let sum = 0
        for (let dy = 0; dy < 2; dy++) {
          for (let dx = 0; dx < 2; dx++) {
            sum += pixels[(Math.min(sh - 1, y * 2 + dy) * sw + Math.min(sw - 1, x * 2 + dx)) * 4 + channel]!
          }
        }
        averaged[(y * width + x) * 4 + channel] = Math.floor(sum / 4)
      }
    }
  }
  for (let pass = 0; pass < 3; pass++) {
    for (const horizontal of [true, false]) {
      const filtered = new Uint8ClampedArray(averaged.length)
      for (let y = 0; y < height; y++) {
        for (let x = 0; x < width; x++) {
          for (let channel = 0; channel < 4; channel++) {
            let sum = 0
            for (let step = -1; step <= 1; step++) {
              const ix = horizontal ? Math.min(width - 1, Math.max(0, x + step)) : x
              const iy = horizontal ? y : Math.min(height - 1, Math.max(0, y + step))
              sum += averaged[(iy * width + ix) * 4 + channel]!
            }
            filtered[(y * width + x) * 4 + channel] = Math.floor(sum / 3)
          }
        }
      }
      averaged = filtered
    }
  }
  frame.data.set(averaged)
  ctx.putImageData(frame, 0, 0)
  return result
}

export function wallpaper(width: number, height: number, diagnostic = false, workspace = false) {
  const key = workspace ? 'workspace' : diagnostic ? 'diagnostic' : 'legacy'
  const saved = cache.get(key)
  if (saved?.width === width && saved.height === height) return saved.levels
  const scale = Math.min(1, 1024 / Math.max(width, height))
  const levels = [paintBase(
    Math.max(1, Math.round(width * scale)), Math.max(1, Math.round(height * scale)), width <= 730, workspace, diagnostic,
  )]
  for (let level = 1; level < 7; level++) levels.push(smaller(levels[level - 1]!))
  cache.set(key, { width, height, levels })
  return levels
}

export function setWallpaperDiagnostic(value: boolean) {
  scene.diagnostic = value
  refreshWallpaper()
}

function refreshWallpaper() {
  const base = wallpaper(innerWidth, innerHeight, scene.diagnostic)[0]!
  const workspace = wallpaper(innerWidth, innerHeight, false, true)[0]!
  document.body.style.backgroundImage = 'url("' + base.toDataURL() + '")'
  document.body.style.backgroundSize = '100vw 100vh'
  document.documentElement.style.setProperty('--ka-wallpaper-image', 'url("' + workspace.toDataURL() + '")')
  window.dispatchEvent(new Event('softglass-wallpaper'))
}

let resizeFrame = 0
window.addEventListener('resize', () => {
  if (resizeFrame) return
  resizeFrame = requestAnimationFrame(() => {
    resizeFrame = 0
    refreshWallpaper()
  })
})

