<script setup lang="ts">
import NexioIcon from './NexioIcon.vue'

interface NativeWindow extends Window {
  chrome?: { webview?: { postMessage: (message: string) => void } }
  PersonalOsHost?: { openWorkspace: () => void }
}

const emit = defineEmits<{ opened: [] }>()
const host = window as NativeWindow
const available = !!(host.PersonalOsHost || host.chrome?.webview)

function open() {
  if (host.PersonalOsHost) host.PersonalOsHost.openWorkspace()
  else host.chrome?.webview?.postMessage('open-workspace')
  emit('opened')
}
</script>

<template>
  <button v-if="available" class="ka-native-workspace" type="button" title="打开原工作台" @click="open">
    <NexioIcon name="settings" :size="17" /><span>原工作台</span>
  </button>
</template>
