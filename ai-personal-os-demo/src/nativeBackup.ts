type BackupResult = { ok: boolean; cancelled?: boolean }
const hostWindow = window as Window & {
  PersonalOsHost?: { exportBackup?: (id: string, body: string) => void }
  __personalOsBackupReply?: (id: string, result: BackupResult) => void
}
let pending: { id: string; resolve: (saved: boolean) => void; reject: (error: Error) => void } | undefined
export const nativeBackupAvailable = typeof hostWindow.PersonalOsHost?.exportBackup === 'function'

hostWindow.__personalOsBackupReply = (id, result) => {
  if (!pending || pending.id !== id) return
  const request = pending
  pending = undefined
  if (result?.ok) request.resolve(true)
  else if (result?.cancelled) request.resolve(false)
  else request.reject(new Error('备份保存失败，请检查所选位置是否可写。'))
}

export function exportNativeBackup(body: string): Promise<boolean> {
  if (!nativeBackupAvailable || pending) return Promise.reject(new Error('请先完成当前备份保存。'))
  return new Promise((resolve, reject) => {
    const id = crypto.randomUUID()
    pending = { id, resolve, reject }
    try { hostWindow.PersonalOsHost!.exportBackup!(id, body) }
    catch { pending = undefined; reject(new Error('无法打开系统保存位置，请重试。')) }
  })
}
