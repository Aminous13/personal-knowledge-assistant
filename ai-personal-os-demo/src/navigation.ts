import type symbols from './assets/nexio-icons.json'

interface NavigationLink {
  path: string
  title: string
  icon: keyof typeof symbols
}

export const homeReminders = { path: '/', hash: '#home-reminders' }
export const apiSettingsLocation = {path:'/settings',query:{api:'1'}}

export const knowledgeLinks: (NavigationLink & { short: string })[] = [
  { path: '/', title: '助手工作台', short: '助手', icon: 'album' },
  { path: '/library', title: '知识库', short: '知识库', icon: 'notes' },
]

export const actionLinks: NavigationLink[] = [
  { path: '/goals', title: '目标与规划', icon: 'favorites' },
  { path: '/schedule', title: '日程', icon: 'weeks' },
  { path: '/reminders', title: '提醒', icon: 'alarm' },
]

