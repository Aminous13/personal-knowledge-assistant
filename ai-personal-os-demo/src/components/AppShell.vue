<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { appearanceDraft, appearanceOpen, visibleAppearance } from '../appearance'
import { NAlert, NInput, NModal } from 'naive-ui'
import { ArrowUpRight, FileText, ListTodo, Search } from 'lucide-vue-next'
import AppSidebar from './AppSidebar.vue'
import AppearancePreview from './AppearancePreview.vue'
import AppHeader from './AppHeader.vue'
import TaskDetailDrawer from './TaskDetailDrawer.vue'
import { useGlassOverlays } from '../liquidGlass'
import { setWorkspaceWallpaper } from '../softglass/wallpaper'
import { knowledge } from '../knowledge'
import { openTask, store } from '../store'

useGlassOverlays()
watch(() => visibleAppearance.value.wallpaper, setWorkspaceWallpaper, { immediate: true })
const route = useRoute()
const motion = ref('ka-tab')
const depth = (path: string) => path === '/' || path === '/library' ? 0 : 1
watch(() => route.path, (to, from) => {
  motion.value = depth(to) > depth(from) ? 'ka-push' : depth(to) < depth(from) ? 'ka-pop' : 'ka-tab'
}, { flush: 'sync' })


const surfaceStyle = computed(() => ({
  '--ka-wallpaper-brightness': visibleAppearance.value.brightness + '%',
  '--ka-material-blur': visibleAppearance.value.blur + 'px',
  '--ka-material-blur-light': Math.round(visibleAppearance.value.blur / 2) + 'px',
}))
const query = ref('')
const matches = (text: string) => text.toLowerCase().includes(query.value.trim().toLowerCase())
const sourceResults = computed(() => knowledge.sources.filter(source => matches(source.title) || matches(source.body)).slice(0, 5))
const taskResults = computed(() => store.tasks.filter(task => matches(task.title)).slice(0, 5))

function onKey(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    store.searchOpen = !store.searchOpen
  }
}

onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div class="ka-stage" :data-preview="appearanceOpen" :data-material="visibleAppearance.material" :data-progressive="visibleAppearance.progressive" :style="surfaceStyle">
    <div class="ka-shell">
      <div class="ka-wallpaper-plane" data-wallpaper-plane aria-hidden="true"></div>
      <AppSidebar />
      <div class="ka-main">
        <AppHeader />
        <main class="ka-content">
          <NAlert v-if="store.storageError" type="error">{{ store.storageError }}</NAlert>
          <RouterView v-slot="{ Component, route: displayedRoute }">
            <div class="ka-route-stage">
              <Transition :name="motion">
                <div :key="displayedRoute.path" class="ka-route-page">
                  <component :is="Component" />
                </div>
              </Transition>
            </div>
          </RouterView>
        </main>
      </div>
      <TaskDetailDrawer />
      <NModal v-model:show="store.searchOpen" preset="card" title="快速搜索" class="ka-dialog ka-search-dialog">
        <NInput v-model:value="query" placeholder="搜索资料或任务…" autofocus><template #prefix><Search :size="16" /></template></NInput>
        <div class="ka-quick-list">
          <RouterLink v-for="source in sourceResults" :key="source.id" :to="{ path: '/library', query: { source: source.id } }" @click="store.searchOpen = false">
            <FileText :size="16" /><span>{{ source.title }}</span><ArrowUpRight :size="15" />
          </RouterLink>
          <button v-for="task in taskResults" :key="task.id" @click="store.searchOpen = false; openTask(task.id)">
            <ListTodo :size="16" /><span>{{ task.title }}</span><ArrowUpRight :size="15" />
          </button>
          <p v-if="!sourceResults.length && !taskResults.length" class="ka-empty">没有找到匹配的资料或任务。</p>
        </div>
      </NModal>
    </div>
    <AppearancePreview v-model:draft="appearanceDraft" />
  </div>
</template>

