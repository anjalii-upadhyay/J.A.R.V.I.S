package com.jarvis.assistant

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent

/** The app's two notifications: the permanent "listening" one, and "Tap to start" after a phone restart. */
object Notifications {
    private const val LISTENING_CHANNEL = "listening"
    private const val START_CHANNEL = "start"
    const val LISTENING_ID = 1
    const val START_ID = 2

    private fun channels(context: Context) {
        val manager = context.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(LISTENING_CHANNEL, "Listening for Jarvis", NotificationManager.IMPORTANCE_LOW)
        )
        manager.createNotificationChannel(
            NotificationChannel(START_CHANNEL, "Start listening", NotificationManager.IMPORTANCE_DEFAULT)
        )
    }

    private fun openApp(context: Context, start: Boolean): PendingIntent {
        val intent = Intent(context, MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            .putExtra(MainActivity.EXTRA_START, start)
        return PendingIntent.getActivity(
            context, if (start) 1 else 0, intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
    }

    fun listening(context: Context, text: String): Notification {
        channels(context)
        val stop = PendingIntent.getService(
            context, 2, Intent(context, ListenService::class.java).setAction(ListenService.ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE,
        )
        return Notification.Builder(context, LISTENING_CHANNEL)
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("Jarvis is listening for its name")
            .setContentText(text)
            .setOngoing(true)
            .setContentIntent(openApp(context, false))
            .addAction(Notification.Action.Builder(null, "Stop", stop).build())
            .build()
    }

    /** After a phone restart Android forbids starting the microphone in the background, so ask for a tap. */
    fun tapToStart(context: Context) {
        channels(context)
        val notification = Notification.Builder(context, START_CHANNEL)
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentTitle("Jarvis")
            .setContentText("Tap to start listening for Jarvis")
            .setAutoCancel(true)
            .setContentIntent(openApp(context, true))
            .build()
        context.getSystemService(NotificationManager::class.java).notify(START_ID, notification)
    }
}
