package com.jarvis.assistant

import android.Manifest
import android.annotation.SuppressLint
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioRecordingConfiguration
import android.media.MediaRecorder
import android.media.ToneGenerator
import android.media.audiofx.AcousticEchoCanceler
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.speech.tts.TextToSpeech
import android.util.Log
import ai.onnxruntime.OrtEnvironment

/**
 * The foreground service (type microphone): reads the microphone at 16 kHz, runs the "hey jarvis" model on the
 * phone, and on a detection hands the audio to a [VoiceSession] until Jarvis goes back to sleep.
 * Nothing leaves the phone while it is only listening for the name.
 */
class ListenService : Service() {
    companion object {
        const val ACTION_STOP = "com.jarvis.assistant.STOP"
        const val ACTION_RELOAD = "com.jarvis.assistant.RELOAD" // the address changed: drop any open session
        private const val TAG = "Jarvis"
        private const val PRE_ROLL_SAMPLES = WakeWordDetector.SAMPLE_RATE * 3 / 2 // 1.5 s
        private const val COOLDOWN_MS = 2000L
    }

    private lateinit var prefs: Prefs
    private val main = Handler(Looper.getMainLooper())
    private var tts: TextToSpeech? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var thread: Thread? = null
    @Volatile private var running = false
    @Volatile private var session: VoiceSession? = null
    @Volatile private var phoneLink: PhoneLink? = null
    @Volatile private var silenced = false
    @Volatile private var resetDetector = false
    @Volatile private var lastDetection = 0L
    private var recordingCallback: AudioManager.AudioRecordingCallback? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        prefs = Prefs(this)
        tts = TextToSpeech(this) { }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                prefs.listening = false
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_RELOAD -> {
                session?.stop()
                phoneLink?.reload() // the poll for phone commands must use the new address too
                return START_STICKY
            }
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            stopSelf()
            return START_NOT_STICKY
        }
        val notification = Notifications.listening(this, "Say \"Hey Jarvis\"")
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(Notifications.LISTENING_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
        } else {
            startForeground(Notifications.LISTENING_ID, notification)
        }
        if (!running) {
            running = true
            Live.running = true
            wakeLock = (getSystemService(Context.POWER_SERVICE) as PowerManager)
                .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "Jarvis:listening").apply { acquire() }
            thread = Thread({ listen() }, "Jarvis microphone").apply { start() }
            // Phone commands (torch, alarms, ...) arrive whenever the service runs, asleep or woken.
            phoneLink = PhoneLink(this, prefs).also { it.start() }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        running = false
        Live.running = false
        Live.status = "Not listening"
        Live.score = 0f
        session?.stop()
        phoneLink?.stop()
        phoneLink = null
        thread?.interrupt()
        recordingCallback?.let { (getSystemService(Context.AUDIO_SERVICE) as AudioManager).unregisterAudioRecordingCallback(it) }
        wakeLock?.let { if (it.isHeld) it.release() }
        tts?.shutdown()
        super.onDestroy()
    }

    private fun setStatus(text: String) {
        if (Live.status == text) return
        Live.status = text
        main.post {
            if (running) {
                getSystemService(NotificationManager::class.java)
                    .notify(Notifications.LISTENING_ID, Notifications.listening(this, text))
            }
        }
    }

    @SuppressLint("MissingPermission") // checked in onStartCommand
    private fun listen() {
        setStatus("Getting ready")
        val detector = try {
            WakeWordDetector(
                OrtEnvironment.getEnvironment(),
                assets.open("melspectrogram.onnx").use { it.readBytes() },
                assets.open("embedding_model.onnx").use { it.readBytes() },
                assets.open("hey_jarvis_v0.1.onnx").use { it.readBytes() },
            )
        } catch (e: Exception) {
            Log.e(TAG, "wake word model failed to load", e)
            setStatus("The wake word model failed to load")
            main.post { stopSelf() }
            return
        }
        val minimum = AudioRecord.getMinBufferSize(16_000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val record = AudioRecord(
            MediaRecorder.AudioSource.VOICE_RECOGNITION, 16_000, AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT, maxOf(minimum, WakeWordDetector.CHUNK * 2 * 8),
        )
        if (record.state != AudioRecord.STATE_INITIALIZED) {
            setStatus("The microphone could not be opened")
            detector.close()
            main.post { stopSelf() }
            return
        }
        // Jarvis's voice from the speaker should not be heard back as the owner talking over it.
        if (AcousticEchoCanceler.isAvailable()) AcousticEchoCanceler.create(record.audioSessionId)?.enabled = true
        watchSilencing(record)
        val audio = getSystemService(Context.AUDIO_SERVICE) as AudioManager
        val preRoll = PreRollBuffer(PRE_ROLL_SAMPLES)
        val buffer = ShortArray(WakeWordDetector.CHUNK)
        record.startRecording()
        try {
            while (running) {
                val n = record.read(buffer, 0, buffer.size)
                if (n <= 0) {
                    Thread.sleep(20)
                    continue
                }
                preRoll.add(buffer, n)
                val current = session
                // During a call Android silences the microphone: pause, and end any conversation.
                val inCall = silenced || audio.mode == AudioManager.MODE_IN_CALL ||
                    (audio.mode == AudioManager.MODE_IN_COMMUNICATION && current == null)
                if (inCall) {
                    current?.stop()
                    setStatus("Paused: the microphone is busy with a call")
                    continue
                }
                if (current != null) {
                    current.addAudio(buffer, n)
                    continue
                }
                if (resetDetector) {
                    resetDetector = false
                    detector.reset()
                }
                setStatus(if (prefs.signedIn) "Listening for \"Hey Jarvis\"" else "Listening (sign in to talk to Jarvis)")
                val score = detector.process(buffer, n) ?: continue
                val now = System.currentTimeMillis()
                Live.setScore(score, now)
                if (tts?.isSpeaking == true || now - lastDetection < COOLDOWN_MS) continue
                if (score >= prefs.threshold) {
                    lastDetection = now
                    woken(preRoll.snapshot())
                    preRoll.clear()
                }
            }
        } catch (e: InterruptedException) {
            // stopping
        } finally {
            record.stop()
            record.release()
            detector.close()
        }
    }

    /** Android 10+ says when it silences our microphone (a phone call, or another app recording). */
    private fun watchSilencing(record: AudioRecord) {
        if (Build.VERSION.SDK_INT < 29) return
        val callback = object : AudioManager.AudioRecordingCallback() {
            override fun onRecordingConfigChanged(configs: MutableList<AudioRecordingConfiguration>) {
                val mine = configs.firstOrNull { it.clientAudioSessionId == record.audioSessionId }
                silenced = mine?.isClientSilenced ?: false
            }
        }
        (getSystemService(Context.AUDIO_SERVICE) as AudioManager).registerAudioRecordingCallback(callback, main)
        recordingCallback = callback
    }

    /** "Hey Jarvis" was heard: a short tone, then talk to Jarvis. */
    private fun woken(preRoll: ShortArray) {
        Log.i(TAG, "wake word detected (score ${Live.score})")
        try {
            ToneGenerator(AudioManager.STREAM_MUSIC, 60).apply {
                startTone(ToneGenerator.TONE_PROP_BEEP, 120)
                main.postDelayed({ release() }, 400)
            }
        } catch (e: RuntimeException) {
            // no tone: not important
        }
        if (!prefs.signedIn) {
            say("Sign in to Jarvis in the app first.")
            Live.notice("Heard \"Hey Jarvis\", but the app is not signed in")
            return
        }
        setStatus("Waking Jarvis")
        val made = VoiceSession(this, prefs, preRoll) { reason, sayAloud ->
            Log.i(TAG, "back to listening ($reason)")
            session = null
            resetDetector = true
            lastDetection = System.currentTimeMillis()
            if (sayAloud != null) {
                say(sayAloud)
                Live.notice(if (sayAloud == VoiceSession.UNREACHABLE) "Can't reach Jarvis" else sayAloud)
            }
        }
        session = made
        setStatus("Talking to Jarvis")
        made.start()
    }

    private fun say(text: String) {
        main.post { tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jarvis-notice") }
    }
}
