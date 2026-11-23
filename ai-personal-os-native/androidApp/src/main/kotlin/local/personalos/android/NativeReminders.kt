package local.personalos.android

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import org.json.JSONObject

internal object NativeReminders {
    private const val CHANNEL = "tasks"
    private fun prefs(context: Context) = context.getSharedPreferences("reminders", Context.MODE_PRIVATE)
    private fun manager(context: Context) = context.getSystemService(NotificationManager::class.java)
    private fun snapshot(context: Context) = JSONObject(prefs(context).getString("snapshot", "{}")!!)

    fun allowed(context: Context): Boolean {
        val runtimeAllowed = Build.VERSION.SDK_INT < 33 || context.checkSelfPermission(
            android.Manifest.permission.POST_NOTIFICATIONS,
        ) == PackageManager.PERMISSION_GRANTED
        return runtimeAllowed && manager(context).areNotificationsEnabled() &&
            manager(context).getNotificationChannel(CHANNEL)?.importance != NotificationManager.IMPORTANCE_NONE
    }

    private fun alarm(context: Context, id: String): PendingIntent {
        val intent = Intent(context, ReminderReceiver::class.java)
            .setAction("task")
            .setData(Uri.parse("personalos://task/" + Uri.encode(id)))
        return PendingIntent.getBroadcast(
            context, 0, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    @Synchronized
    fun sync(context: Context, raw: String) {
        require(raw.length <= 131072)
        val next = JSONObject(raw)
        val tasks = next.getJSONArray("tasks")
        require(tasks.length() <= 1000)
        val ids = mutableSetOf<String>()
        val activeDeliveryKeys = mutableSetOf<String>()
        for (index in 0 until tasks.length()) {
            val task = tasks.getJSONObject(index)
            require(task.getString("id").length in 1..128 && ids.add(task.getString("id")))
            require(task.getString("title").length in 1..500 && task.getLong("at") > 0)
            activeDeliveryKeys.add(task.getString("id") + ":" + task.getLong("at"))
        }
        val enabled = next.getBoolean("enabled")
        val alarms = context.getSystemService(AlarmManager::class.java)
        val previous = snapshot(context).optJSONArray("tasks")
        if (previous != null) {
            for (index in 0 until previous.length()) {
                alarms.cancel(alarm(context, previous.getJSONObject(index).getString("id")))
            }
        }
        val notifications = manager(context)
        for (notification in notifications.activeNotifications) {
            if (notification.notification.channelId == CHANNEL &&
                (!enabled || notification.tag !in ids)) {
                notifications.cancel(notification.tag, notification.id)
            }
        }
        val preferences = prefs(context)
        val editor = preferences.edit().putString("snapshot", next.toString())
        for ((key, value) in preferences.all) {
            if (value is Boolean && key !in activeDeliveryKeys) editor.remove(key)
        }
        editor.commit()
        restore(context)
    }

    @Synchronized
    fun restore(context: Context) {
        manager(context).createNotificationChannel(
            NotificationChannel(CHANNEL, "待办提醒", NotificationManager.IMPORTANCE_DEFAULT),
        )
        val data = snapshot(context)
        if (!data.optBoolean("enabled")) return
        val tasks = data.optJSONArray("tasks") ?: return
        val alarms = context.getSystemService(AlarmManager::class.java)
        for (index in 0 until tasks.length()) {
            val task = tasks.getJSONObject(index)
            val at = task.getLong("at")
            val deliveredKey = task.getString("id") + ":" + at
            if (!prefs(context).getBoolean(deliveredKey, false)) {
                alarms.setAndAllowWhileIdle(
                    AlarmManager.RTC_WAKEUP, maxOf(at, System.currentTimeMillis() + 1000),
                    alarm(context, task.getString("id")),
                )
            }
        }
    }

    @Synchronized
    fun deliver(context: Context, id: String) {
        val data = snapshot(context)
        if (!data.optBoolean("enabled") || !allowed(context)) return
        val tasks = data.optJSONArray("tasks") ?: return
        for (index in 0 until tasks.length()) {
            val task = tasks.getJSONObject(index)
            val at = task.getLong("at")
            val deliveredKey = id + ":" + at
            if (task.getString("id") != id || at > System.currentTimeMillis() ||
                prefs(context).getBoolean(deliveredKey, false)) continue
            val intent = Intent(context, KnowledgeActivity::class.java)
                .putExtra("openTasks", true)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
            val open = PendingIntent.getActivity(
                context, 0, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
            val notification = Notification.Builder(context, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_dialog_info)
                .setContentTitle("待办提醒")
                .setContentText(task.getString("title"))
                .setContentIntent(open)
                .setAutoCancel(true)
                .build()
            try {
                manager(context).notify(id, 1, notification)
                prefs(context).edit().putBoolean(deliveredKey, true).commit()
            } catch (_: SecurityException) {
                // Permission may be revoked after checking it.
            }
        }
    }
}

class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        try {
            if (intent.action == "task") {
                NativeReminders.deliver(context, intent.data?.lastPathSegment ?: return)
            } else {
                NativeReminders.restore(context)
            }
        } catch (_: Exception) {
            // A corrupt snapshot must not crash a system-delivered broadcast.
        }
    }
}
