import { beforeEach, expect, it, vi } from 'vitest'
const exportBackup = vi.fn()
beforeEach(() => {
  vi.resetModules(); exportBackup.mockReset()
  vi.stubGlobal('window', { PersonalOsHost: { exportBackup } })
})
it('系统确认保存后才报告成功，保存期间禁止重复请求', async () => {
  const api = await import('../src/nativeBackup')
  const saved = api.exportNativeBackup('{"format":"personal-os-export"}')
  await expect(api.exportNativeBackup('{}')).rejects.toThrow('当前备份')
  const id = exportBackup.mock.calls[0][0]
  ;(window as any).__personalOsBackupReply(id, { ok: true })
  await expect(saved).resolves.toBe(true)
})
it('取消选择与保存失败分别回报，均允许重试', async () => {
  const api = await import('../src/nativeBackup')
  const cancelled = api.exportNativeBackup('{}')
  ;(window as any).__personalOsBackupReply(exportBackup.mock.calls[0][0], { ok: false, cancelled: true })
  await expect(cancelled).resolves.toBe(false)
  const failed = api.exportNativeBackup('{}')
  ;(window as any).__personalOsBackupReply(exportBackup.mock.calls[1][0], { ok: false })
  await expect(failed).rejects.toThrow('保存失败')
})
