<script setup lang="ts">
import { ref, watch } from 'vue'
import { NModal } from 'naive-ui'
import { FileUp } from 'lucide-vue-next'
import { saveSource, type Source } from '../knowledge'

const show = defineModel<boolean>('show', { required: true })
const props = defineProps<{ source?: Source }>()
const emit = defineEmits<{ saved: [source: Source] }>()
const title = ref('')
const category = ref('')
const body = ref('')
const kind = ref<Source['kind']>('笔记')
const error = ref('')
const busy = ref(false)
let readVersion = 0
watch(show, open => {
  readVersion++
  busy.value = false
  if (!open) return
  title.value = props.source?.title ?? ''
  category.value = props.source?.category ?? ''
  body.value = props.source?.body ?? ''
  kind.value = props.source?.kind ?? '笔记'
  error.value = ''
})

async function readFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  error.value = ''
  if (!/\.(txt|md)$/i.test(file.name) || file.size > 500_000) {
    error.value = '请选择不超过 500 KB 的 TXT 或 Markdown 文件。'
    return
  }
  const version = ++readVersion
  busy.value = true
  try {
    const content = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()).trim()
    if (version !== readVersion) return
    if (!content) throw new Error('empty')
    body.value = content
    title.value = file.name.replace(/\.(txt|md)$/i, '').slice(0, 100)
    kind.value = /\.md$/i.test(file.name) ? 'MD' : 'TXT'
  } catch {
    if (version === readVersion) error.value = '无法读取正文。请选择包含内容的 UTF-8 文本文件。'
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
  }
  saveSource(source)
  show.value = false
  emit('saved', source)
}
</script>

<template>
  <NModal v-model:show="show" preset="card" :title="source ? '编辑资料' : '添加资料'" class="ka-dialog">
    <form class="ka-form" @submit.prevent="submit">
      <label v-if="!source" class="ka-file-picker">
        <FileUp :size="20" />
        <span><strong>{{ busy ? '正在读取文件…' : '选择文件' }}</strong><small>TXT 或 Markdown · 500 KB</small></span>
        <input type="file" accept=".txt,.md,text/plain,text/markdown" :disabled="busy" @change="readFile" />
      </label>
      <label>标题<input v-model="title" placeholder="给这份资料起个名字" maxlength="100" required /></label>
      <label>分类<input v-model="category" placeholder="如学习笔记、工作方法" maxlength="32" /></label>
      <label>正文<textarea v-model="body" rows="7" placeholder="粘贴文本或直接写笔记" maxlength="500000" required /></label>
      <p v-if="error" class="ka-error" role="alert">{{ error }}</p>
      <div class="ka-form-actions">
        <button type="button" class="ka-button" @click="show = false">取消</button>
        <button type="submit" class="ka-button ka-primary" :disabled="busy">保存资料</button>
      </div>
    </form>
  </NModal>
</template>

