package com.jarvis.assistant

import android.Manifest
import android.annotation.SuppressLint
import android.annotation.TargetApi
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.hardware.camera2.CameraAccessException
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.location.Location
import android.location.LocationManager
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.MediaPlayer
import android.media.RingtoneManager
import android.net.Uri
import android.os.BatteryManager
import android.os.Build
import android.os.CancellationSignal
import android.os.SystemClock
import android.provider.AlarmClock
import android.provider.Settings
import android.util.Log
import org.json.JSONObject
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference
import kotlin.math.roundToInt

/**
 * Phone actions for Jarvis: torch, battery and place, sound modes, volume, alarms and timers, and "find my phone".
 * [run] never throws: a failure comes back as a result with one short sentence Jarvis can read aloud.
 */
class PhoneCommands(context: Context) {
    companion object {
        private const val TAG = "Jarvis"
        private const val LOCATION_BUDGET_MS = 8_000L
    }

    private val app: Context = context.applicationContext
    private val screen = ScreenCommands(app)
    private val audio: AudioManager? = app.getSystemService(Context.AUDIO_SERVICE) as? AudioManager
    private val notifications: NotificationManager? = app.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager
    private val cameras: CameraManager? = app.getSystemService(Context.CAMERA_SERVICE) as? CameraManager
    private val locations: LocationManager? = app.getSystemService(Context.LOCATION_SERVICE) as? LocationManager
    private val timer: ScheduledExecutorService = Executors.newSingleThreadScheduledExecutor { r ->
        Thread(r, "Jarvis phone timer").apply { isDaemon = true }
    }

    private var torchId: String? = null
    private val torchGeneration = AtomicInteger()
    @Volatile private var torchWanted = false

    private val ringLock = Any()
    private var ringThread: Thread? = null

    /** What the sound settings were before "find my phone" changed them. */
    private class Saved(val ringer: Int, val alarm: Int, val ring: Int, val music: Int, val filter: Int?)

    fun run(cmd: String, args: JSONObject): PhoneResult = try {
        when (cmd) {
            "torch_on" -> torch(true, args)
            "torch_off" -> torch(false, args)
            "status" -> status()
            "ring" -> ring(args)
            "alarm" -> setAlarm(args)
            "timer" -> setTimer(args)
            "volume" -> volume(args)
            "sound_silent" -> {
                if (!policyGranted()) PhoneResult.failure(PhoneText.NEED_DND)
                else setRinger(AudioManager.RINGER_MODE_SILENT, "silent")
            }
            "sound_vibrate" -> setRinger(AudioManager.RINGER_MODE_VIBRATE, "vibrate")
            "sound_normal" -> soundNormal()
            "sound_dnd_on" -> setDnd(true)
            "sound_dnd_off" -> setDnd(false)
            else -> if (ScreenCommands.handles(cmd)) screen.run(cmd, args) else PhoneResult.failure("I don't know that phone command.")
        }
    } catch (e: SecurityException) {
        Log.w(TAG, "phone command $cmd: not allowed", e)
        PhoneResult.failure("Android didn't allow that; check the Jarvis app's permissions.")
    } catch (e: Exception) {
        Log.w(TAG, "phone command $cmd failed", e)
        PhoneResult.failure(PhoneText.FAILED)
    }

    /** Stops anything still running (the ring) when the link stops. */
    fun shutdown() {
        stopRing()
        timer.shutdownNow()
    }

    // ---- torch ----

    private fun torchCameraId(): String? {
        torchId?.let { return it }
        val manager = cameras ?: return null
        for (id in manager.cameraIdList) {
            val flash = manager.getCameraCharacteristics(id).get(CameraCharacteristics.FLASH_INFO_AVAILABLE)
            if (flash == true) {
                torchId = id
                return id
            }
        }
        return null
    }

    private fun torch(on: Boolean, args: JSONObject): PhoneResult {
        val manager = cameras ?: return PhoneResult.failure(PhoneText.NO_TORCH)
        val id = torchCameraId() ?: return PhoneResult.failure(PhoneText.NO_TORCH)
        val generation = torchGeneration.incrementAndGet()
        try {
            manager.setTorchMode(id, on)
        } catch (e: CameraAccessException) {
            return PhoneResult.failure(PhoneText.TORCH_BUSY)
        }
        torchWanted = on
        val seconds = if (on) PhoneProtocol.torchSeconds(args) else null
        if (seconds != null) {
            timer.schedule(Runnable {
                if (torchGeneration.get() == generation) {
                    torchWanted = false
                    try { manager.setTorchMode(id, false) } catch (e: Exception) { }
                }
            }, seconds.toLong(), TimeUnit.SECONDS)
        }
        return PhoneResult.success(JSONObject().put("torch", on))
    }

    // ---- battery and place ----

    private fun status(): PhoneResult {
        val sticky = app.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
            ?: return PhoneResult.failure(PhoneText.NO_BATTERY)
        val percent = PhoneProtocol.batteryPercent(
            sticky.getIntExtra(BatteryManager.EXTRA_LEVEL, -1),
            sticky.getIntExtra(BatteryManager.EXTRA_SCALE, -1),
        )
        if (percent < 0) return PhoneResult.failure(PhoneText.NO_BATTERY)
        val charging = PhoneProtocol.isCharging(
            sticky.getIntExtra(BatteryManager.EXTRA_STATUS, -1),
            sticky.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0),
        )
        val data = JSONObject().put("battery", percent).put("charging", charging)
        val fix = try { currentFix() } catch (e: Exception) { null }
        if (fix != null) {
            data.put("lat", fix.lat).put("lon", fix.lon)
            if (fix.accuracy >= 0) data.put("acc", fix.accuracy.roundToInt())
        }
        return PhoneResult.success(data)
    }

    private fun hasLocationPermission(): Boolean =
        app.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED ||
            app.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED

    private fun Location.toFix() = Fix(latitude, longitude, if (hasAccuracy()) accuracy else -1f, time)

    /** A fresh fix if the phone can get one in a few seconds, else the best last known one; null when there is none. */
    @SuppressLint("MissingPermission") // checked in hasLocationPermission
    private fun currentFix(): Fix? {
        val manager = locations ?: return null
        if (!hasLocationPermission()) return null
        if (Build.VERSION.SDK_INT >= 30) {
            liveFix(manager)?.let { return it }
        }
        val known = ArrayList<Fix>()
        for (provider in manager.getProviders(true)) {
            try {
                manager.getLastKnownLocation(provider)?.let { known.add(it.toFix()) }
            } catch (e: Exception) {
                // this provider needs a permission we do not have: try the others
            }
        }
        return PhoneProtocol.bestFix(known)
    }

    @TargetApi(30)
    @SuppressLint("MissingPermission")
    private fun liveFix(manager: LocationManager): Fix? {
        val enabled = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER).filter {
            try { manager.isProviderEnabled(it) } catch (e: Exception) { false }
        }
        val deadline = SystemClock.elapsedRealtime() + LOCATION_BUDGET_MS
        for ((index, provider) in enabled.withIndex()) {
            val remaining = deadline - SystemClock.elapsedRealtime()
            if (remaining < 500) break
            val budget = if (index == enabled.lastIndex) remaining else minOf(remaining, 5_000L)
            val found = AtomicReference<Location?>(null)
            val latch = CountDownLatch(1)
            val signal = CancellationSignal()
            try {
                manager.getCurrentLocation(provider, signal, { runnable -> runnable.run() }, { location ->
                    found.set(location)
                    latch.countDown()
                })
                if (!latch.await(budget, TimeUnit.MILLISECONDS)) signal.cancel()
            } catch (e: InterruptedException) {
                signal.cancel()
                throw e
            } catch (e: Exception) {
                continue // this provider is not allowed: try the next
            }
            found.get()?.let { return it.toFix() }
        }
        return null
    }

    // ---- sound modes and volume ----

    private fun policyGranted(): Boolean = notifications?.isNotificationPolicyAccessGranted == true

    private fun setRinger(mode: Int, name: String): PhoneResult {
        val manager = audio ?: return PhoneResult.failure(PhoneText.FAILED)
        try {
            manager.setRingerMode(mode)
        } catch (e: SecurityException) {
            return PhoneResult.failure(PhoneText.NEED_DND)
        }
        if (manager.getRingerMode() != mode) return PhoneResult.failure("The phone didn't switch to $name mode.")
        return PhoneResult.success(JSONObject().put("mode", name))
    }

    private fun soundNormal(): PhoneResult {
        val manager = notifications
        if (manager != null && policyGranted() && manager.currentInterruptionFilter != NotificationManager.INTERRUPTION_FILTER_ALL) {
            manager.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_ALL)
        }
        return setRinger(AudioManager.RINGER_MODE_NORMAL, "normal")
    }

    private fun setDnd(on: Boolean): PhoneResult {
        val manager = notifications ?: return PhoneResult.failure(PhoneText.FAILED)
        if (!policyGranted()) return PhoneResult.failure(PhoneText.NEED_DND)
        manager.setInterruptionFilter(
            if (on) NotificationManager.INTERRUPTION_FILTER_PRIORITY else NotificationManager.INTERRUPTION_FILTER_ALL
        )
        return PhoneResult.success(JSONObject().put("dnd", on))
    }

    private fun volume(args: JSONObject): PhoneResult {
        val level = PhoneProtocol.level(args) ?: return PhoneResult.failure("Tell me a volume level from 0 to 100.")
        val manager = audio ?: return PhoneResult.failure(PhoneText.FAILED)
        manager.setStreamVolume(
            AudioManager.STREAM_MUSIC,
            PhoneProtocol.volumeIndex(level, manager.getStreamMaxVolume(AudioManager.STREAM_MUSIC)),
            0,
        )
        try {
            manager.setStreamVolume(
                AudioManager.STREAM_RING,
                PhoneProtocol.volumeIndex(level, manager.getStreamMaxVolume(AudioManager.STREAM_RING)),
                0,
            )
        } catch (e: SecurityException) {
            return PhoneResult.failure("Media volume is set, but the ringer volume needs Do Not Disturb access for the Jarvis app.")
        }
        return PhoneResult.success(JSONObject().put("level", level))
    }

    // ---- alarms and timers ----

    private fun setAlarm(args: JSONObject): PhoneResult {
        val hour = PhoneProtocol.hour(args) ?: return PhoneResult.failure("Tell me the hour for the alarm.")
        val minute = PhoneProtocol.minute(args)
        val intent = Intent(AlarmClock.ACTION_SET_ALARM)
            .putExtra(AlarmClock.EXTRA_HOUR, hour)
            .putExtra(AlarmClock.EXTRA_MINUTES, minute)
        val label = PhoneProtocol.label(args)
        if (label.isNotEmpty()) intent.putExtra(AlarmClock.EXTRA_MESSAGE, label)
        return launchClock(intent, "alarms", JSONObject().put("hour", hour).put("minute", minute))
    }

    private fun setTimer(args: JSONObject): PhoneResult {
        val seconds = PhoneProtocol.timerSeconds(args) ?: return PhoneResult.failure("Tell me how long the timer should run.")
        val intent = Intent(AlarmClock.ACTION_SET_TIMER).putExtra(AlarmClock.EXTRA_LENGTH, seconds)
        val label = PhoneProtocol.label(args)
        if (label.isNotEmpty()) intent.putExtra(AlarmClock.EXTRA_MESSAGE, label)
        return launchClock(intent, "timers", JSONObject().put("seconds", seconds))
    }

    /** Opens the clock app without its screen. A background service may only start an activity with the overlay permission. */
    private fun launchClock(intent: Intent, what: String, data: JSONObject): PhoneResult {
        if (!Settings.canDrawOverlays(app)) return PhoneResult.failure(PhoneText.NEED_OVERLAY)
        intent.putExtra(AlarmClock.EXTRA_SKIP_UI, true).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (intent.resolveActivity(app.packageManager) == null) {
            return PhoneResult.failure("No clock app on this phone can set $what.")
        }
        app.startActivity(intent)
        return PhoneResult.success(data)
    }

    // ---- find my phone ----

    /**
     * Rings loudly for a few seconds: ringer normal, Do Not Disturb off (if allowed), volumes at maximum, the alarm
     * sound looped on the alarm stream and the torch blinking. The sound starts here; a worker thread blinks, waits
     * and then puts everything back, so the command loop is free at once.
     */
    private fun ring(args: JSONObject): PhoneResult {
        val manager = audio ?: return PhoneResult.failure(PhoneText.FAILED)
        val seconds = PhoneProtocol.ringSeconds(args)
        synchronized(ringLock) {
            stopRing()
            val allowed = policyGranted()
            val saved = Saved(
                manager.getRingerMode(),
                manager.getStreamVolume(AudioManager.STREAM_ALARM),
                manager.getStreamVolume(AudioManager.STREAM_RING),
                manager.getStreamVolume(AudioManager.STREAM_MUSIC),
                if (allowed) notifications?.currentInterruptionFilter else null,
            )
            if (allowed) {
                try { notifications?.setInterruptionFilter(NotificationManager.INTERRUPTION_FILTER_ALL) } catch (e: Exception) { }
            }
            try { manager.setRingerMode(AudioManager.RINGER_MODE_NORMAL) } catch (e: Exception) { }
            for (stream in listOf(AudioManager.STREAM_ALARM, AudioManager.STREAM_RING, AudioManager.STREAM_MUSIC)) {
                try { manager.setStreamVolume(stream, manager.getStreamMaxVolume(stream), 0) } catch (e: Exception) { }
            }
            val player = startAlarmSound()
            val flash = try { torchCameraId() } catch (e: Exception) { null }
            if (player == null && flash == null) {
                restoreSound(saved)
                return PhoneResult.failure("I couldn't make the phone ring.")
            }
            val thread = Thread({ ringBody(seconds, player, saved) }, "Jarvis ring")
            ringThread = thread
            thread.start()
        }
        return PhoneResult.success(JSONObject().put("seconds", seconds))
    }

    /** The default alarm sound (or the ringtone), looped on the alarm stream; null when none can be played. */
    private fun startAlarmSound(): MediaPlayer? {
        val uris = ArrayList<Uri>()
        try { RingtoneManager.getActualDefaultRingtoneUri(app, RingtoneManager.TYPE_ALARM)?.let { uris.add(it) } } catch (e: Exception) { }
        RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)?.let { uris.add(it) }
        RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)?.let { uris.add(it) }
        for (uri in uris) {
            val player = MediaPlayer()
            try {
                player.setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
                player.setDataSource(app, uri)
                player.setLooping(true)
                player.prepare()
                player.start()
                return player
            } catch (e: Exception) {
                Log.w(TAG, "ring sound $uri failed", e)
                try { player.release() } catch (ignored: Exception) { }
            }
        }
        return null
    }

    private fun blink(on: Boolean) {
        try {
            val id = torchCameraId() ?: return
            cameras?.setTorchMode(id, on)
        } catch (e: Exception) {
            // the torch is busy or gone: the sound still rings
        }
    }

    private fun ringBody(seconds: Int, player: MediaPlayer?, saved: Saved) {
        val end = SystemClock.elapsedRealtime() + seconds * 1000L
        var lit = false
        try {
            while (SystemClock.elapsedRealtime() < end) {
                lit = !lit
                blink(lit)
                Thread.sleep(400)
            }
        } catch (e: InterruptedException) {
            // stopped early: restore below
        } finally {
            try { player?.stop() } catch (e: Exception) { }
            try { player?.release() } catch (e: Exception) { }
            blink(torchWanted)
            restoreSound(saved)
        }
    }

    /** Volumes first, then the ringer mode, then Do Not Disturb, so the ringer mode the owner had wins. */
    private fun restoreSound(saved: Saved) {
        val manager = audio ?: return
        try { manager.setStreamVolume(AudioManager.STREAM_ALARM, saved.alarm, 0) } catch (e: Exception) { }
        try { manager.setStreamVolume(AudioManager.STREAM_MUSIC, saved.music, 0) } catch (e: Exception) { }
        try { manager.setStreamVolume(AudioManager.STREAM_RING, saved.ring, 0) } catch (e: Exception) { }
        try { manager.setRingerMode(saved.ringer) } catch (e: Exception) { }
        val filter = saved.filter
        if (filter != null && filter != NotificationManager.INTERRUPTION_FILTER_ALL && filter != NotificationManager.INTERRUPTION_FILTER_UNKNOWN) {
            try { notifications?.setInterruptionFilter(filter) } catch (e: Exception) { }
        }
    }

    /** Ends a ring in progress and waits (briefly) for it to put the sound settings back. */
    private fun stopRing() {
        val thread = ringThread ?: return
        ringThread = null
        thread.interrupt()
        try { thread.join(3_000) } catch (e: InterruptedException) { Thread.currentThread().interrupt() }
    }
}
