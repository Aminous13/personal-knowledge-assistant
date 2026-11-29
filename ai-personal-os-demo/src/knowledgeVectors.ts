import { sourceChunks, type Citation, type Source } from './knowledge'
import { embedTexts, embeddingDimensions } from './knowledgeModel'

const storeName = 'documents'
const batchSize = 10
type VectorEntry = { paragraph: number; vector: Float32Array }
type DocumentIndex = { id: string; fingerprint: string; model: string; entries: VectorEntry[] }

let opening: Promise<IDBDatabase> | undefined
function openIndex() {
  opening ??= new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open('personal-os-vectors', 1)
    request.onupgradeneeded = () => request.result.createObjectStore(storeName, { keyPath: 'id' })
    request.onerror = () => reject(request.error)
    request.onsuccess = () => {
      request.result.onversionchange = () => {
        request.result.close()
        opening = undefined
      }
      resolve(request.result)
    }
  }).catch(error => {
    opening = undefined
    throw error
  })
  return opening
}

async function throughIndex<T>(mode: IDBTransactionMode, operation: (store: IDBObjectStore) => IDBRequest<T>) {
  const database = await openIndex()
  return new Promise<T>((resolve, reject) => {
    const transaction = database.transaction(storeName, mode)
    const request = operation(transaction.objectStore(storeName))
    transaction.oncomplete = () => resolve(request.result)
    transaction.onabort = () => reject(transaction.error ?? request.error)
  })
}

async function fingerprint(source: Source) {
  const input = new TextEncoder().encode(source.pdfPages ? JSON.stringify([source.body, source.pdfPages]) : source.body)
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', input))
  return Array.from(hash, byte => byte.toString(16).padStart(2, '0')).join('')
}

async function currentIndex(source: Source, model: string): Promise<DocumentIndex | undefined> {
  const saved = await throughIndex('readonly', store => store.get(source.id))
  if (saved?.model === model && saved.fingerprint === await fingerprint(source)) return saved as DocumentIndex
}

export async function hasVectorIndex(source: Source, model: string) {
  return Boolean(await currentIndex(source, model))
}

export async function forgetVectorIndex(id: string) {
  await throughIndex('readwrite', store => store.delete(id))
}

export async function clearVectorIndexes() {
  await throughIndex('readwrite', store => store.clear())
}

export async function vectorIndexCount() {
  return throughIndex('readonly', store => store.count())
}

export async function indexSource(
  source: Source, model: string, stillCurrent: () => boolean, progress: (done: number, total: number) => void,
) {
  const existing = await currentIndex(source, model)
  if (existing) return existing.entries.length
  const chunks = sourceChunks(source)
  if (!chunks.length) throw new Error('EMPTY_SOURCE')
  const hash = await fingerprint(source)
  const entries: VectorEntry[] = []
  progress(0, chunks.length)
  for (let offset = 0; offset < chunks.length; offset += batchSize) {
    if (!stillCurrent()) throw new Error('SOURCE_CHANGED')
    const batch = chunks.slice(offset, offset + batchSize)
    const vectors = await embedTexts(batch.map(chunk => chunk.excerpt), 'document', model)
    batch.forEach(({ paragraph }, index) => entries.push({ paragraph, vector: vectors[index] }))
    progress(entries.length, chunks.length)
  }
  if (!stillCurrent()) throw new Error('SOURCE_CHANGED')
  await throughIndex('readwrite', store => store.put({ id: source.id, fingerprint: hash, model, entries }))
  return entries.length
}

export async function semanticCitations(question: string, sources: Source[], model: string) {
  const indexed = await Promise.all(sources.map(async source => ({ source, index: await currentIndex(source, model) })))
  if (!indexed.some(item => item.index?.entries.length)) return []
  const [query] = await embedTexts([question], 'query', model)
  const matches = indexed.flatMap(({ source, index }) => {
    if (!index) return []
    const chunks = sourceChunks(source)
    return index.entries.flatMap(({ paragraph, vector }) => {
      const chunk = chunks[paragraph - 1]
      const excerpt = chunk?.excerpt
      if (!excerpt || vector.length !== embeddingDimensions) return []
      let similarity = 0
      for (let i = 0; i < query.length; i++) similarity += query[i] * vector[i]
      return similarity >= 0.30 ? [{ sourceId: source.id, title: source.title, paragraph, excerpt, ...(chunk.page ? {page: chunk.page} : {}), similarity }] : []
    })
  })
  return matches.sort((a, b) => b.similarity - a.similarity).slice(0, 4)
    .map(({ similarity: _similarity, ...citation }) => citation)
}

export function combineCitations(semantic: Citation[], keywords: Citation[]): Citation[] {
  const merged = new Map<string, { citation: Citation; score: number }>()
  for (const matches of [semantic, keywords]) {
    matches.forEach((citation, index) => {
      const id = JSON.stringify([citation.sourceId, citation.paragraph])
      const previous = merged.get(id)?.score ?? 0
      // Reciprocal rank fusion compares result ranks across the two search methods.
      merged.set(id, { citation, score: previous + 1 / (60 + index + 1) })
    })
  }
  const seen = new Set<string>()
  return [...merged.values()].sort((a, b) => b.score - a.score)
    .filter(({ citation }) => {
      if (seen.has(citation.excerpt)) return false
      seen.add(citation.excerpt)
      return true
    })
    .slice(0, 4).map(({ citation }) => citation)
}
