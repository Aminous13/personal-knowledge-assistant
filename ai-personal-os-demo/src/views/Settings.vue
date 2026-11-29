<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Bell, ChevronLeft, Database, Download, Palette, Settings2, Sparkles } from 'lucide-vue-next'
import { NSelect, useDialog, useMessage } from 'naive-ui'
import { appearance, appearanceOpen, applyAppearance, themeChoices, useWorkspaceGlass } from '../appearance'
import { wallpapers } from '../wallpapers'
import { preferences } from '../preferences'
import { knowledge } from '../knowledge'
import { modelAvailable, modelChannels, modelStatus, readModelStatus, type ModelChannel } from '../knowledgeModel'
import { clearVectorIndexes, vectorIndexCount } from '../knowledgeVectors'
import { store } from '../store'
import { nativeRemindersAvailable, nativeReminderPermission, requestNativeReminderPermission } from '../nativeReminders'
import { day } from '../domain'
import { createWorkspaceBackup, parseWorkspaceBackup, restoreWorkspaceBackup, maxBackupBytes } from '../workspaceBackup'
import ApiSettingsDialog from '../components/ApiSettingsDialog.vue'
import NativeWorkspaceButton from '../components/NativeWorkspaceButton.vue'
import { exportNativeBackup, nativeBackupAvailable } from '../nativeBackup'

const dialog = useDialog()
const message = useMessage()
const glass = useWorkspaceGlass('panel')
const modelsOpen = ref(false)
const route=useRoute(),router=useRouter()
watch(()=>route.query.api,value=>{if(value==='1')modelsOpen.value=true})
watch(modelsOpen,open=>{if(!open && route.query.api)void router.replace({path:route.path,query:{...route.query,api:undefined}})})
const modelsError = ref('')
const indexCount = ref<number>()
const clearing = ref(false)
const waitingPermission = ref(false)
watch(nativeReminderPermission, permission => {
  if (!waitingPermission.value || permission === 'unknown') return
  waitingPermission.value = false
  if (permission === 'granted') preferences.systemNotifications = true
  else message.warning('请在系统设置中允许 Personal OS 发送通知。')
})
function toggleSystemNotifications(event: Event) {
  const input = event.target as HTMLInputElement
  input.checked = preferences.systemNotifications
  if (preferences.systemNotifications) preferences.systemNotifications = false
  else if (nativeReminderPermission.value === 'granted') preferences.systemNotifications = true
  else {
    waitingPermission.value = true
    nativeReminderPermission.value = 'unknown'
    requestNativeReminderPermission()
  }
}
const materials = { soft: '柔光玻璃', frosted: '清透磨砂', solid: '哑光实色' }
const openTasks = computed(() => store.tasks.filter(task => !['done', 'cancelled'].includes(task.status)).length)

async function refreshModelStatus() {
  modelsError.value = ''
  try { await readModelStatus() }
  catch { modelsError.value = '模型状态读取失败，请重试。' }
}
onMounted(() => {
  if(route.query.api==='1')modelsOpen.value=true
  if (modelAvailable) void refreshModelStatus()
  void vectorIndexCount().then(count => { indexCount.value = count }).catch(() => {})
})

function connectionText(channel: ModelChannel) {
  const source = modelStatus.value?.[channel].source
  return source === 'saved' ? '已配置' : source === 'answer' ? '沿用问答配置' : source === 'workspace' ? '沿用原工作台' : source === 'missing' ? '待配置' : '读取中…'
}

const exporting = ref(false)
async function exportData() {
  if (exporting.value) return
  exporting.value = true
  try {
    const body = JSON.stringify(createWorkspaceBackup(), null, 2)
    if (new TextEncoder().encode(body).length > maxBackupBytes) throw Error('备份超过 20 MB，请先整理资料。')
    if (nativeBackupAvailable) {
      if (await exportNativeBackup(body)) message.success('备份已保存')
      return
    }
    const blob = new Blob([body], { type: 'application/json;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'PersonalOS-数据导出-' + day() + '.json'
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    message.success('已生成数据导出文件')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '导出未完成，请重试。')
  } finally { exporting.value = false }
}

const importInput = ref<HTMLInputElement>()
const restoring = ref(false)
const importError = ref('')
async function importData(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  importError.value = ''
  try {
    if (file.size > maxBackupBytes) throw new Error('文件超过 20 MB，请选择较小的备份文件。')
    const backup = parseWorkspaceBackup(await file.text())
    dialog.warning({
      title: '确认覆盖本机数据？',
      content: '备份包含 ' + backup.knowledge.sources.length + ' 份资料、' + backup.knowledge.history.length + ' 条查询、' + backup.workspace.tasks.length + ' 项任务、' + backup.workspace.goals.length + ' 个目标和 ' + backup.workspace.proposals.length + ' 条草案。将覆盖当前资料、任务、目标、草案、容量、外观和偏好，并清理向量索引。建议先导出当前数据。恢复后应用将重新载入。',
      positiveText: '覆盖并恢复', negativeText: '取消',
      onPositiveClick: async () => {
        restoring.value = true
        try { await restoreWorkspaceBackup(backup); window.location.reload() }
        catch (error) { importError.value = error instanceof Error ? error.message : '恢复失败，原数据已保留。'; message.error(importError.value) }
        finally { restoring.value = false }
      },
    })
  } catch (error) { importError.value = error instanceof Error ? error.message : '无法读取备份文件'; message.error(importError.value) }
}

function clearHistory() {
  dialog.warning({
    title: '清空查询记录？', content: '将删除当前设备保存的历史问题、回答和引用记录。',
    positiveText: '清空记录', negativeText: '取消',
    onPositiveClick: () => {
      knowledge.history = []
      message.success('查询记录已清空')
    },
  })
}
function clearIndexes() {
  dialog.warning({
    title: '清理向量索引？', content: '清理后，资料需要重新建立向量索引才能参与语义检索。资料正文仍可通过关键词查找。',
    positiveText: '清理索引', negativeText: '取消',
    onPositiveClick: async () => {
      clearing.value = true
      try {
        await clearVectorIndexes()
        indexCount.value = 0
        message.success('向量索引已清理')
      } catch { message.error('索引清理未完成，请重试。') }
      finally { clearing.value = false }
    },
  })
}
</script>

<template>
  <div class="ka-page ka-settings-page">
    <RouterLink class="ka-tasks-back" to="/"><ChevronLeft :size="16" />助手工作台</RouterLink>
    <div class="ka-library-title"><div><h1>设置</h1><p>让知识助手更适合你的使用习惯。</p></div><span class="ka-settings-saved" role="status">{{ preferences.storageError ? '设置尚未保存' : '设置自动保存' }}</span></div>
    <p v-if="preferences.storageError" class="ka-error" role="alert">{{ preferences.storageError }}</p>

    <section v-glass="glass" class="ka-panel ka-workspace-glass ka-settings-section" aria-labelledby="settings-models">
      <header class="ka-panel-head"><span class="ka-icon ka-icon-blue"><Sparkles :size="18" /></span><div><h2 id="settings-models">API 与模型</h2><p>集中管理向量检索、知识问答与 AI 规划的 API Key。</p></div></header>
      <div class="ka-settings-body">
        <template v-if="modelAvailable">
          <div v-for="channel in modelChannels" :key="channel" class="ka-setting-row">
            <div><strong>{{ channel === 'embedding' ? '向量检索' : channel === 'answer' ? '知识问答' : 'AI 规划' }}</strong><small>{{ modelStatus?.[channel].model ?? '正在读取模型…' }}</small></div>
            <span class="ka-settings-status">{{ connectionText(channel) }}</span>
          </div>
          <p v-if="modelsError" class="ka-error" role="alert">{{ modelsError }} <button @click="refreshModelStatus">重试</button></p>
        </template>
        <p v-else class="ka-settings-note">向量、问答与 AI 规划的 Key 统一在这里管理。保存和测试连接需使用 Windows 或 Android 应用。</p>
        <button class="ka-button" @click="modelsOpen = true"><Settings2 :size="15" />管理 API Key</button>
        <label class="ka-setting-row">
          <span><strong>默认开启 AI 问答</strong><small>新打开助手时，用检索到的原文生成回答。</small></span>
          <input v-model="preferences.defaultAI" type="checkbox" role="switch" :disabled="!modelAvailable" />
        </label>
        <p class="ka-settings-note">向量索引需在资料详情中确认建立。启用 AI 问答后，问题和最多四段原文会发送给百炼。</p>
      </div>
    </section>

    <section v-glass="glass" class="ka-panel ka-workspace-glass ka-settings-section" aria-labelledby="settings-reminders">
      <header class="ka-panel-head"><span class="ka-icon ka-icon-amber"><Bell :size="18" /></span><div><h2 id="settings-reminders">待办提醒</h2><p>调整首页临期任务的呈现方式。</p></div></header>
      <div class="ka-settings-body">
        <label class="ka-setting-row"><span><strong>首页临期气泡</strong><small>将接近截止时间的任务提到首页右上角。</small></span><input v-model="preferences.imminentEnabled" type="checkbox" role="switch" /></label>
        <label class="ka-setting-row"><span><strong>提前提醒</strong><small>按任务截止时间计算，未填写时按当天 24:00。</small></span><NSelect v-model:value="preferences.imminentHours" class="ka-hours-select" :disabled="!preferences.imminentEnabled" aria-label="提前提醒" :options="[6,12,24].map(value => ({label:value+' 小时内',value}))" /></label>
        <label class="ka-setting-row"><span><strong>气泡随波浮动</strong><small>缓慢起伏与侧倾，展开或悬停时停稳。</small></span><input v-model="preferences.bubbleMotion" type="checkbox" role="switch" :disabled="!preferences.imminentEnabled" /></label>
        <label class="ka-setting-row"><span><strong>系统通知</strong><small>在任务详情中设置提醒时间，完成或删除任务后取消通知。</small></span><input :checked="preferences.systemNotifications" type="checkbox" role="switch" :disabled="!nativeRemindersAvailable" @change="toggleSystemNotifications" /></label>
        <p class="ka-settings-note">{{ nativeRemindersAvailable ? 'Windows 需保持应用或托盘运行，并允许系统通知；Android 需允许通知，系统省电可能延迟提醒，强行停止应用后需重新打开。' : '网页版显示应用内提醒，Windows 和 Android 版支持系统通知。' }} 动效遵循系统的“减少动态效果”设置。</p>
      </div>
    </section>

    <section v-glass="glass" class="ka-panel ka-workspace-glass ka-settings-section" aria-labelledby="settings-appearance">
      <header class="ka-panel-head"><span class="ka-icon ka-icon-violet"><Palette :size="18" /></span><div><h2 id="settings-appearance">外观</h2><p>预览壁纸和玻璃材质后应用。</p></div></header>
      <div class="ka-settings-body">
        <div class="ka-theme-choices" role="group" aria-label="界面主题">
          <button v-for="theme in themeChoices" :key="theme.id" type="button" :data-choice="theme.id" :aria-pressed="appearance.theme === theme.id" @click="applyAppearance({...appearance,theme:theme.id})">
            <span class="ka-theme-sample" aria-hidden="true">Aa<span></span></span><strong>{{ theme.label }}</strong><small>{{ theme.description }}</small>
          </button>
        </div>
        <div class="ka-setting-row"><div><strong>{{ appearance.theme === 'glass' ? wallpapers[appearance.wallpaper].label : '主题与壁纸预览' }}</strong><small>{{ appearance.theme === 'glass' ? materials[appearance.material] + ' · 模糊 ' + appearance.blur + ' · 亮度 ' + appearance.brightness + '%' : '两套主题共用页面布局、表单和开合动画' }}</small></div><button class="ka-button" @click="appearanceOpen = true">外观预览</button></div>
      </div>
    </section>

    <section v-glass="glass" class="ka-panel ka-workspace-glass ka-settings-section" aria-labelledby="settings-data">
      <header class="ka-panel-head"><span class="ka-icon ka-icon-blue"><Database :size="18" /></span><div><h2 id="settings-data">本机数据</h2><p>{{ knowledge.sources.length }} 份资料 · {{ openTasks }} 项未完成任务 · {{ knowledge.history.length }} 条查询记录</p></div></header>
      <div class="ka-settings-body">
        <div class="ka-setting-row"><div><strong>导出数据</strong><small>保存资料、问答记录、目标任务、外观和偏好为 JSON 文件。</small></div><button class="ka-button" :disabled="exporting" @click="exportData"><Download :size="15" />{{ exporting ? '正在保存…' : '导出' }}</button></div>
        <div class="ka-setting-row"><div><strong>导入恢复</strong><small>从 Personal OS JSON 备份恢复，确认后覆盖本机数据（最大 20 MB）。</small></div><button class="ka-button" :disabled="restoring" @click="importInput?.click()">{{ restoring ? '正在恢复…' : '选择备份' }}</button><input ref="importInput" type="file" accept="application/json,.json" hidden @change="importData" /></div>
        <p v-if="importError" class="ka-error" role="alert">{{ importError }}</p>
        <p class="ka-settings-note">API Key 保存在系统凭据库。向量索引保存在当前设备，可根据原文重新建立。</p>
        <div class="ka-setting-row"><div><strong>查询记录</strong><small>{{ knowledge.history.length }} 条历史问题与回答</small></div><button class="ka-button" :disabled="!knowledge.history.length" @click="clearHistory">清空记录</button></div>
        <div class="ka-setting-row"><div><strong>向量索引</strong><small>{{ indexCount === undefined ? '暂时无法读取索引数量' : indexCount + ' 份资料的本机索引' }}</small></div><button class="ka-button" :disabled="clearing || !indexCount" @click="clearIndexes">{{ clearing ? '正在清理…' : '清理索引' }}</button></div>
        <NativeWorkspaceButton />
      </div>
    </section>
    <ApiSettingsDialog v-model:show="modelsOpen" />
  </div>
</template>

<style scoped>
.ka-settings-page { max-width: 850px; margin-inline: auto; padding-bottom: 18px; }
.ka-settings-saved { color: #bccfe0; font-size: 11px; white-space: nowrap; }
.ka-settings-body { padding: 0 19px 15px; }
.ka-setting-row { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 14px 0; border-top: 1px solid #ffffff17; }
.ka-setting-row > div, .ka-setting-row > span:first-child { min-width: 0; }
.ka-setting-row strong { display: block; color: #edf4ff; font-size: 13px; font-weight: 500; }
.ka-setting-row small { display: block; color: #b5c6d8; font-size: 11px; margin-top: 5px; line-height: 1.6; }
.ka-setting-row input[type=checkbox] { appearance: none; position: relative; flex: none; width: 36px; height: 21px; margin: 0; border: 1px solid #c6ddff36; border-radius: 99px; background: #ffffff17; cursor: pointer; }
.ka-setting-row input[type=checkbox]::after { content: ''; position: absolute; left: 3px; top: 3px; width: 13px; height: 13px; border-radius: 50%; background: #d9e6f3; transition: transform 180ms ease; }
.ka-setting-row input:checked { background: #a6c7e779; border-color: #cfebff70; }
.ka-setting-row input:checked::after { transform: translateX(15px); background: #fff; }
.ka-setting-row input:disabled { opacity: .4; cursor: default; }
.ka-setting-row input:focus-visible { outline: 2px solid #b6d7ff; outline-offset: 3px; }
.ka-setting-row select { flex: none; max-width: 130px; padding: 7px 9px; color: #dce9fb; background: #23313dc9; border: 1px solid #d3e7ff38; border-radius: 9px; font: inherit; font-size: 12px; }
.ka-setting-row .ka-button { flex: none; white-space: nowrap; }
.ka-settings-note { color: #afc0d3; font-size: 11px; line-height: 1.7; margin: 8px 0; }
.ka-settings-status { color: #c6dfec; font-size: 11px; white-space: nowrap; }
.ka-settings-section .ka-settings-body > .ka-button { margin-bottom: 12px; }
@media (max-width:730px) {
  .ka-settings-body { padding-inline: 13px; }
  .ka-setting-row { gap: 12px; }
}
@media (prefers-reduced-motion:reduce) { .ka-setting-row input::after { transition: none; } }
</style>
