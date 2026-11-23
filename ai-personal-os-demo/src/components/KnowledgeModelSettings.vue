<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { NModal } from 'naive-ui'
import { channelModels, modelStatus, readModelStatus, updateModel, testModel, type ModelChannel } from '../knowledgeModel'

const show = defineModel<boolean>('show', { required: true })
const forms = reactive({
  embedding: { label: '向量模型', model: 'qwen3.7-text-embedding', key: '', feedback: '' },
  answer: { label: '问答模型', model: 'qwen3.7-plus', key: '', feedback: '' },
})
const channels: ModelChannel[] = ['embedding', 'answer']
const working = ref(false)
const error = ref('')

watch(show, async open => {
  for (const channel of channels) {
    forms[channel].key = ''
    forms[channel].feedback = ''
  }
  error.value = ''
  if (!open) return
  working.value = true
  try {
    const status = await readModelStatus()
    for (const channel of channels) forms[channel].model = status[channel].model
  } catch {
    error.value = '暂时无法读取模型设置。请重新打开此窗口。'
  } finally {
    working.value = false
  }
})

async function change(channel: ModelChannel, remove = false) {
  const form = forms[channel]
  const key = form.key.trim()
  if (working.value) return
  working.value = true
  form.feedback = ''
  try {
    if (remove) await updateModel(channel)
    else await updateModel(channel, form.model, key || undefined)
    form.key = ''
    form.model = modelStatus.value?.[channel].model ?? channelModels[channel][0]
    form.feedback = remove ? '已清除本助手保存的 Key' : '已保存到系统凭据库'
  } catch {
    form.feedback = '保存未完成。请检查 Key 格式和系统凭据库。'
  } finally {
    working.value = false
  }
}

async function test(channel: ModelChannel) {
  if (working.value) return
  working.value = true
  forms[channel].feedback = '正在发送少量测试内容…'
  try {
    const result = await testModel(channel)
    forms[channel].feedback = result.connected ? '连接成功' : '连接未成功'
  } catch { forms[channel].feedback = '连接失败，请核对 Key、模型权限和网络。' }
  finally { working.value = false }
}

function status(channel: ModelChannel) {
  const source = modelStatus.value?.[channel].source
  if (source === 'saved') return '已单独配置'
  if (source === 'workspace') return '沿用原工作台'
  return source === 'missing' ? '待配置' : ''
}
</script>

<template>
  <NModal v-model:show="show" preset="card" title="知识助手模型设置" class="ka-dialog"
    :closable="!working" :close-on-esc="!working" :mask-closable="!working">
    <p class="ka-model-status" v-if="error" role="alert">{{ error }}</p>
    <form v-for="channel in channels" :key="channel" class="ka-form ka-channel-form" @submit.prevent="change(channel)">
      <h3>{{ forms[channel].label }} <small>{{ status(channel) }}</small></h3>
      <label>模型
        <select v-model="forms[channel].model" :disabled="working">
          <option v-for="model in channelModels[channel]" :key="model" :value="model">{{ model }}</option>
        </select>
      </label>
      <label>{{ forms[channel].label }} API Key
        <input v-model="forms[channel].key" type="password" autocomplete="new-password" maxlength="512"
          placeholder="已有 Key 时留空可保留" :disabled="working" />
      </label>
      <p v-if="forms[channel].feedback" class="ka-model-status" role="status">{{ forms[channel].feedback }}</p>
      <div class="ka-form-actions">
        <button v-if="modelStatus?.[channel].source !== 'missing'" type="button" class="ka-button" :disabled="working" @click="test(channel)">测试连接</button>
        <button v-if="modelStatus?.[channel].source === 'saved'" type="button" class="ka-button"
          :disabled="working" @click="change(channel, true)">清除此 Key</button>
        <button type="submit" class="ka-button ka-primary" :disabled="working || (!forms[channel].key.trim() && modelStatus?.[channel].source === 'missing')">保存此通道</button>
      </div>
    </form>
  </NModal>
</template>
