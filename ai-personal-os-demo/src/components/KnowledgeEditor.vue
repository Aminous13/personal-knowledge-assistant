<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { NModal } from 'naive-ui'
import { FileUp } from 'lucide-vue-next'
import { saveSource, type Source } from '../knowledge'
import { extractPdf, pdfImportError, pdfLimits } from '../pdfImport'

const show = defineModel<boolean>('show', { required: true })
const props = defineProps<{ source?: Source }>()
const emit = defineEmits<{ saved: [source: Source] }>()
const title = ref('')
const category = ref('')
const body = ref('')
const kind = ref<Source['kind']>('笔记')
const error = ref('')
const busy = ref(false)
const pdfPages = ref<string[]>()
const notice = ref('')
const progress = ref('')
let controller: AbortController | undefined
let readVersion = 0
watch(show, open => {
  controller?.abort()
  readVersion++
  busy.value = false
  if (!open) return
  title.value = props.source?.title ?? ''
  category.value = props.source?.category ?? ''
  body.value = props.source?.body ?? ''
  kind.value = props.source?.kind ?? '笔记'
  pdfPages.value = props.source?.pdfPages
  notice.value = ''
  progress.value = ''
  error.value = ''
})
onBeforeUnmount(() => { readVersion++; controller?.abort() })

async function readFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  error.value = ''
  const isPdf = /\.pdf$/i.test(file.name)
  if (!/\.(txt|md|pdf)$/i.test(file.name) || file.size > (isPdf ? pdfLimits.bytes : 500_000)) {
    error.value = '请选择不超过 20 MB 的 PDF，或不超过 500 KB 的 TXT、Markdown 文件。'
    return
  }
  const version = ++readVersion
  controller?.abort()
  controller = new AbortController()
  busy.value = true
  notice.value = ''
  progress.value = '正在读取文件…'
  try {
    const result = isPdf ? await extractPdf(file, {signal:controller.signal, progress:(page,total)=>{
      if(version === readVersion) progress.value = `正在提取第 ${page} / ${total} 页…`
    }}) : undefined
    const content = result?.body ?? new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()).trim()
    if (version !== readVersion) return
    if (!content) throw new Error('empty')
    body.value = content
    title.value = file.name.replace(/\.(txt|md|pdf)$/i, '').slice(0, 100)
    kind.value = isPdf ? 'PDF' : /\.md$/i.test(file.name) ? 'MD' : 'TXT'
    pdfPages.value = result?.pages
    if (result) notice.value = `已提取 ${result.pages.length} 页，保存后可检索并引用页码。` + (result.emptyPages.length ? `第 ${result.emptyPages.slice(0,12).join('、')}${result.emptyPages.length>12?'等':''} 页未提取到文字，可能为空白或扫描页；扫描内容需要 OCR。` : '')
  } catch (failure) {
    if (version === readVersion) error.value = isPdf ? pdfImportError(failure) : '无法读取正文。请选择包含内容的 UTF-8 文本文件。'
  } finally {
    if (version === readVersion) busy.value = false
  }
}

function submit() {
  if (busy.value) return
  if (!title.value.trim() || !body.value.trim()) {
    error.value = '请填写资料标题和正文。'
    return
  }
  if (new TextEncoder().encode(body.value).length > 500_000) {
    error.value = '资料正文不能超过 500 KB。'
    return
  }
  const source = {
    id: props.source?.id ?? crypto.randomUUID(),
    title: title.value.trim(), body: body.value.trim(), kind: kind.value,
    category: category.value.trim() || '未分类', updated: Date.now(),
    ...(kind.value === 'PDF' && pdfPages.value ? {pdfPages:pdfPages.value} : {}),
  }
  saveSource(source)
  show.value = false
  emit('saved', source)
}
</script>

<template>
  <NModal :internal-appear="true" transform-origin="mouse" v-model:show="show" preset="card" :title="source ? '编辑资料' : '添加资料'" class="ka-dialog">
    <form class="ka-form" @submit.prevent="submit">
      <label v-if="!source" class="ka-file-picker">
        <FileUp :size="20" />
        <span><strong aria-live="polite">{{ busy ? progress : '选择文件' }}</strong><small>PDF · 20 MB / 300 页，TXT / Markdown · 500 KB</small></span>
        <input type="file" accept=".pdf,.txt,.md,application/pdf,text/plain,text/markdown" :disabled="busy" @change="readFile" />
      </label>
      <label>标题<input v-model="title" placeholder="给这份资料起个名字" maxlength="100" required /></label>
      <label>分类<input v-model="category" placeholder="如学习笔记、工作方法" maxlength="32" /></label>
      <label>{{ kind === 'PDF' ? '提取正文（只读）' : '正文' }}<textarea v-model="body" :readonly="kind === 'PDF' && !!pdfPages" rows="7" placeholder="粘贴文本或直接写笔记" maxlength="500000" required /></label>
      <p v-if="!source || kind === 'PDF'" class="ka-model-status">PDF 在本机提取文字，仅保存正文和页码；扫描件暂不支持 OCR，不保存原 PDF 文件。</p>
      <p v-if="notice" class="ka-model-status" role="status">{{ notice }}</p>
      <p v-if="error" class="ka-error" role="alert">{{ error }}</p>
      <div class="ka-form-actions">
        <button type="button" class="ka-button" @click="show = false">取消</button>
        <button type="submit" class="ka-button ka-primary" :disabled="busy">保存资料</button>
      </div>
    </form>
  </NModal>
</template>

