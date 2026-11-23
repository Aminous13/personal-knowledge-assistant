<script setup lang="ts">
import NexioIcon from './NexioIcon.vue'
import NativeWorkspaceButton from './NativeWorkspaceButton.vue'
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { NPopover } from 'naive-ui'
import { actionLinks } from '../navigation'
import { store } from '../store'

const route = useRoute()
const menu = ref(false)
</script>

<template>
  <header class="ka-topbar">
    <div class="ka-bar-glass" aria-hidden="true"><span></span><span></span><span></span></div>
    <div class="ka-breadcrumb"><strong>{{ route.meta.title }}</strong></div>
    <div class="ka-topbar-actions">
      <button class="ka-button ka-chrome-control ka-search-trigger" aria-label="快速搜索" title="快速搜索" @click="store.searchOpen = true"><NexioIcon name="search" :size="18" /><kbd>Ctrl K</kbd></button>
      <RouterLink class="ka-button ka-chrome-control ka-import-trigger" aria-label="添加资料" title="添加资料" :to="{ path: '/library', query: { add: '1' } }"><NexioIcon name="add" :size="19" /><span>添加资料</span></RouterLink>
      <RouterLink class="ka-button ka-chrome-control ka-settings-trigger" aria-label="设置" title="设置" to="/settings"><NexioIcon name="settings" :size="21" /></RouterLink>
      <NPopover v-model:show="menu" trigger="click" placement="bottom-end" :show-arrow="false" raw>
        <template #trigger><button class="ka-button ka-chrome-control ka-more-trigger" aria-label="行动计划" :aria-expanded="menu"><NexioIcon name="more" :size="21" /></button></template>
        <nav class="ka-action-menu" aria-label="行动计划">
          <RouterLink v-for="item in actionLinks" :key="item.path" :to="item.path" @click="menu = false">
            <NexioIcon :name="item.icon" :size="19" /><span>{{ item.title }}</span>
          </RouterLink>
          <NativeWorkspaceButton @opened="menu = false" />
        </nav>
      </NPopover>
    </div>
  </header>
</template>

