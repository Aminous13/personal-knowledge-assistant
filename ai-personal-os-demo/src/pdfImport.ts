import workerUrl from 'pdfjs-dist/legacy/build/pdf.worker.min.mjs?url'

export const pdfLimits = { bytes: 20 * 1024 * 1024, pages: 300, textBytes: 500_000 }
export async function extractPdf(file: Pick<File, 'size' | 'arrayBuffer'>, options: {
  signal?: AbortSignal; progress?: (page: number, total: number) => void
} = {}) {
  const check = () => { if (options.signal?.aborted) throw new Error('IMPORT_CANCELLED') }
  check()
  if (file.size > pdfLimits.bytes) throw new Error('PDF_TOO_LARGE')
  const data = new Uint8Array(await file.arrayBuffer())
  if (!new TextDecoder().decode(data.slice(0, 1024)).includes('%PDF-')) throw new Error('PDF_INVALID')
  const pdf = await import('pdfjs-dist/legacy/build/pdf.mjs')
  check()
  const browser = typeof window !== 'undefined'
  if (browser) pdf.GlobalWorkerOptions.workerSrc = workerUrl
  const base = browser ? new URL(import.meta.env.BASE_URL + 'assets/pdfjs/', location.href).href : undefined
  const task = pdf.getDocument({ data,
    ...(base ? { cMapUrl: base + 'cmaps/', cMapPacked: true, standardFontDataUrl: base + 'standard_fonts/', wasmUrl: base + 'wasm/' } : {}),
  })
  const abort = () => { void task.destroy() }
  options.signal?.addEventListener('abort', abort, { once: true })
  try {
    check()
    const document = await task.promise
    if (document.numPages > pdfLimits.pages) throw new Error('PDF_TOO_MANY_PAGES')
    const pages: string[] = [], emptyPages: number[] = []
    let bytes = 0
    for (let number = 1; number <= document.numPages; number++) {
      check()
      const page = await document.getPage(number)
      try {
        const { items } = await page.getTextContent()
        const text = items.map(item => 'str' in item ? item.str + (item.hasEOL ? '\n' : ' ') : '')
          .join('').replace(/([\p{Script=Han}]) +(?=\p{Script=Han})/gu, '$1').replace(/ +\n/g, '\n').trim()
        bytes += new TextEncoder().encode(text).length + 2
        if (bytes > pdfLimits.textBytes) throw new Error('PDF_TEXT_TOO_LARGE')
        pages.push(text)
        if (!text) emptyPages.push(number)
        options.progress?.(number, document.numPages)
      } finally { page.cleanup() }
    }
    check()
    if (emptyPages.length === pages.length) throw new Error('PDF_NO_TEXT')
    return { pages, body: pages.filter(Boolean).join('\n\n'), emptyPages }
  } catch (error) {
    check()
    throw error
  } finally {
    options.signal?.removeEventListener('abort', abort)
    await task.destroy()
  }
}

export function pdfImportError(error: unknown) {
  const code = error instanceof Error ? error.message : ''
  if ((error as {name?: string})?.name === 'PasswordException') return 'PDF 已加密，请先解密后导入。'
  return ({PDF_TOO_LARGE:'PDF 不能超过 20 MB。', PDF_TOO_MANY_PAGES:'PDF 不能超过 300 页，请拆分后导入。',
    PDF_TEXT_TOO_LARGE:'提取正文超过 500 KB，请拆分 PDF 后导入。',
    PDF_NO_TEXT:'未提取到文字。这可能是扫描件，需要先进行 OCR 文字识别后再导入。',
    PDF_INVALID:'这不是有效的 PDF 文件。'} as Record<string,string>)[code] ?? '无法读取 PDF，请检查文件是否损坏或加密。'
}
