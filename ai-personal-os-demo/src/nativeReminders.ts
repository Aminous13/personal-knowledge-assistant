import { ref } from 'vue';
import type { Task } from './domain';

type ReminderPermission = 'unknown' | 'granted' | 'denied' | 'unavailable';
interface ReminderHost {
  syncReminders?: (body: string) => void;
  reminderStatus?: () => void;
  requestReminderPermission?: () => void;
}
interface DesktopBridge {
  postMessage: (value: unknown) => void;
  addEventListener: (type: string, callback: (event: { data: unknown }) => void) => void;
}
const nativeWindow = window as unknown as {
  PersonalOsHost?: ReminderHost;
  chrome?: { webview?: DesktopBridge };
  __personalOsReminderReply?: (data: unknown) => void;
};
const androidHost = nativeWindow.PersonalOsHost;
const desktopBridge = nativeWindow.chrome?.webview;

export const nativeRemindersAvailable = Boolean(androidHost?.syncReminders || desktopBridge);
export const nativeReminderPermission = ref<ReminderPermission>(
  nativeRemindersAvailable ? 'unknown' : 'unavailable',
);

function receiveReminderStatus(data: unknown) {
  if (!data || typeof data !== 'object' || !('permission' in data)) return;
  const permission = data.permission;
  if (permission === 'granted' || permission === 'denied') {
    nativeReminderPermission.value = permission;
  }
}
nativeWindow.__personalOsReminderReply = receiveReminderStatus;
desktopBridge?.addEventListener('message', event => {
  if (event.data && typeof event.data === 'object' &&
      'type' in event.data && event.data.type === 'reminders-status') {
    receiveReminderStatus(event.data);
  }
});

export function refreshNativeReminderPermission() {
  androidHost?.reminderStatus?.();
  desktopBridge?.postMessage({ type: 'reminders-status' });
}

export function requestNativeReminderPermission() {
  androidHost?.requestReminderPermission?.();
  desktopBridge?.postMessage({ type: 'reminders-permission' });
}

export function syncNativeReminders(tasks: Task[], enabled: boolean): boolean {
  const reminders = tasks
    .filter(task => !['done', 'cancelled'].includes(task.status))
    .flatMap(task => {
      if (!task.remindAt || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(task.remindAt)) return [];
      const date = new Date(task.remindAt);
      const timestamp = date.getTime();
      const pad = (value: number) => String(value).padStart(2, '0');
      const roundtrip = `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
      if (!Number.isFinite(timestamp) || timestamp <= 0 || roundtrip !== task.remindAt ||
          !task.id || task.id.length > 128 || !task.title.trim() || task.title.length > 500) return [];
      return [{ id: task.id, title: task.title, at: timestamp }];
    });
  const body = JSON.stringify({ enabled, tasks: reminders });
  if (body.length > 131072 || reminders.length > 1000) return false;
  try {
    if (androidHost?.syncReminders) androidHost.syncReminders(body);
    else desktopBridge?.postMessage({ type: 'reminders-sync', body });
    return nativeRemindersAvailable;
  } catch {
    return false;
  }
}

if (nativeRemindersAvailable) {
  refreshNativeReminderPermission();
  window.addEventListener('focus', refreshNativeReminderPermission);
}
