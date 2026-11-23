import { reactive, watch } from 'vue'
import type { Task } from './domain'
import { remainingTaskTime } from './deadlines'

const key = 'personal-os-preferences-v1'
const defaults = { imminentEnabled: true, imminentHours: 24, bubbleMotion: true, defaultAI: false, systemNotifications: false }

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? 'null')
    return {
      imminentEnabled: typeof saved?.imminentEnabled === 'boolean' ? saved.imminentEnabled : defaults.imminentEnabled,
      imminentHours: [6, 12, 24].includes(saved?.imminentHours) ? saved.imminentHours as number : defaults.imminentHours,
      bubbleMotion: typeof saved?.bubbleMotion === 'boolean' ? saved.bubbleMotion : defaults.bubbleMotion,
      defaultAI: typeof saved?.defaultAI === 'boolean' ? saved.defaultAI : defaults.defaultAI,
      systemNotifications: typeof saved?.systemNotifications === 'boolean' ? saved.systemNotifications : false,
    }
  } catch {
    return { ...defaults }
  }
}

export const preferences = reactive({ ...load(), storageError: '' })
export function preferenceValues() {
  const { imminentEnabled, imminentHours, bubbleMotion, defaultAI, systemNotifications } = preferences
  return { imminentEnabled, imminentHours, bubbleMotion, defaultAI, systemNotifications }
}
watch(preferenceValues, value => {
  try {
    localStorage.setItem(key, JSON.stringify(value))
    preferences.storageError = ''
  } catch {
    preferences.storageError = '当前设备无法保存设置，改动仅在本次打开期间生效。'
  }
}, { flush: 'sync' })

export function imminentRemaining(task: Task, now: Date) {
  if (!preferences.imminentEnabled) return null
  const remaining = remainingTaskTime(task, now)
  return remaining !== null && remaining < preferences.imminentHours * 3_600_000 ? remaining : null
}
