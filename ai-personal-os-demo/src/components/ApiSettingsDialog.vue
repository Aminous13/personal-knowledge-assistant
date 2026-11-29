<script setup lang="ts">
import { onBeforeUnmount, reactive, ref, watch } from 'vue'
import { NModal, NSelect } from 'naive-ui'
import { channelModels, modelChannels, modelAvailable, modelStatus, readModelStatus, updateModel, testModel, type ModelChannel } from '../knowledgeModel'

const show = defineModel<boolean>('show', { required: true })
const forms = reactive({
  embedding: { label: '向量模型', model: 'qwen3.7-text-embedding', key: '', feedback: '' },
  answer: { label: '问答模型', model: 'qwen3.7-plus', key: '', feedback: '' },
  planning: { label: '规划模型', model: 'qwen3.7-plus', key: '', feedback: '' },
})
const channels = modelChannels
const working = ref(false)
const error = ref('')
let session=0
function clearInputs(){for(const channel of channels){forms[channel].key='';forms[channel].feedback=''}}
onBeforeUnmount(()=>{session++;clearInputs()})

watch(show, async open => {
  const current=++session
  clearInputs();error.value='';working.value=false
  if(!open || !modelAvailable)return
  working.value=true
  try {
    const status=await readModelStatus()
    if(current!==session)return
    for(const channel of channels)forms[channel].model=status[channel].model
  }catch{if(current===session)error.value='暂时无法读取 API 设置，请关闭后重试。'}
  finally{if(current===session)working.value=false}
})

async function change(channel: ModelChannel, remove = false) {
  const form = forms[channel]
  const key = form.key.trim()
  const current=session
  if (working.value || !modelAvailable) return
  working.value = true
  form.feedback = ''
  try {
    if (remove) await updateModel(channel)
    else await updateModel(channel, form.model, key || undefined)
    if(current!==session)return
    form.key = ''
    form.model = modelStatus.value?.[channel].model ?? channelModels[channel][0]
    form.feedback = remove ? '已清除本助手保存的 Key' : '已保存到系统凭据库'
  } catch {
    if(current===session)form.feedback = '保存未完成。请检查 Key 格式和系统凭据库。'
  } finally {
    if(current===session)working.value = false
  }
}

async function test(channel: ModelChannel) {
  const current=session
  if (working.value || !modelAvailable) return
  working.value = true
  forms[channel].feedback = '正在发送少量测试内容…'
  try {
    const result = await testModel(channel)
    if(current!==session)return
    forms[channel].feedback = result.connected ? '连接成功' : '连接未成功'
  } catch { if(current===session)forms[channel].feedback = '连接失败，请核对 Key、模型权限和网络。' }
  finally { if(current===session)working.value = false }
}

function status(channel: ModelChannel) {
  const source = modelStatus.value?.[channel].source
  if (source === 'saved') return '已单独配置'
  if (source === 'workspace') return '沿用原工作台'
  if (source === 'answer') return '沿用问答配置'
  return source === 'missing' ? '待配置' : ''
}
</script>

<template>
  <NModal transform-origin="mouse" v-model:show="show" preset="card" title="API Key 管理" class="ka-dialog"
    :closable="!working" :close-on-esc="!working" :mask-closable="!working">
    <p class="ka-model-status">向量、问答、规划可分别选择模型和 API Key。规划未单独配置时沿用问答配置；保存规划通道后独立使用，清除后恢复沿用。</p>
    <p v-if="!modelAvailable" class="ka-model-status" role="status">网页版可查看配置入口；请在 Windows 或 Android 应用中保存和测试 Key。</p>
    <p class="ka-model-status" v-if="error" role="alert">{{ error }}</p>
    <form v-for="channel in channels" :key="channel" class="ka-form ka-channel-form" @submit.prevent="change(channel)">
      <h3>{{ forms[channel].label }} <small>{{ status(channel) }}</small></h3>
      <label>模型
        <NSelect v-model:value="forms[channel].model" :disabled="working || !modelAvailable" :aria-label="forms[channel].label + '选择'" :options="channelModels[channel].map(model=>({label:model,value:model}))" />
      </label>
      <label>{{ forms[channel].label }} API Key
        <input v-model="forms[channel].key" type="password" autocomplete="new-password" :aria-label="forms[channel].label + ' API Key'" maxlength="512"
          placeholder="已有 Key 时留空可保留" :disabled="working || !modelAvailable" />
      </label>
      <p v-if="forms[channel].feedback" class="ka-model-status" role="status">{{ forms[channel].feedback }}</p>
      <div class="ka-form-actions">
        <button v-if="modelStatus?.[channel] && modelStatus[channel].source !== 'missing'" type="button" class="ka-button" :disabled="working || !modelAvailable" @click="test(channel)" :aria-label="'测试' + forms[channel].label + '连接'">测试连接</button>
        <button v-if="modelStatus?.[channel].source === 'saved'" type="button" class="ka-button"
          :disabled="working || !modelAvailable" :aria-label="'清除' + forms[channel].label + ' Key'" @click="change(channel, true)">清除此 Key</button>
        <button type="submit" class="ka-button ka-primary" :disabled="working || !modelAvailable || (!forms[channel].key.trim() && modelStatus?.[channel].source === 'missing')" :aria-label="'保存' + forms[channel].label">保存此通道</button>
      </div>
    </form>
    <p class="ka-model-status">Key 仅提交到系统凭据库，不在页面回显，也不包含在知识库备份中。已有 Key 留空可保留，关闭窗口会清空未保存的输入。</p>
  </NModal>
</template>
