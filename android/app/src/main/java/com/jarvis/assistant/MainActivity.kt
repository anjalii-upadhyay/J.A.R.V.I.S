package com.jarvis.assistant

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.ProgressBar
import android.widget.SeekBar
import android.widget.TextView
import android.widget.Toast

/** The settings screen: address and PIN, Start/Stop listening, wake sensitivity, status and a live wake word meter. */
class MainActivity : Activity() {
    companion object {
        const val EXTRA_START = "start"
        private const val PERMISSIONS_REQUEST = 1
    }

    private lateinit var prefs: Prefs
    private lateinit var server: EditText
    private lateinit var pin: EditText
    private lateinit var account: TextView
    private lateinit var toggle: Button
    private lateinit var status: TextView
    private lateinit var notice: TextView
    private lateinit var sensitivityLabel: TextView
    private lateinit var scoreBar: ProgressBar
    private lateinit var scoreText: TextView
    private val handler = Handler(Looper.getMainLooper())
    private val refresh = object : Runnable {
        override fun run() {
            drawLive()
            handler.postDelayed(this, 150)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        prefs = Prefs(this)
        server = findViewById(R.id.server)
        pin = findViewById(R.id.pin)
        account = findViewById(R.id.account)
        toggle = findViewById(R.id.toggle)
        status = findViewById(R.id.status)
        notice = findViewById(R.id.notice)
        sensitivityLabel = findViewById(R.id.sensitivity_label)
        scoreBar = findViewById(R.id.score_bar)
        scoreText = findViewById(R.id.score_text)

        server.setText(prefs.server)
        findViewById<Button>(R.id.sign_in).setOnClickListener { signIn() }
        toggle.setOnClickListener { if (Live.running) stopListening() else startListening() }

        val sensitivity = findViewById<SeekBar>(R.id.sensitivity)
        // Higher sensitivity = a lower score needed: 0..80 maps to a threshold of 0.90..0.10 (0.50 in the middle).
        sensitivity.progress = ((0.9f - prefs.threshold) * 100).toInt().coerceIn(0, 80)
        sensitivity.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar, value: Int, fromUser: Boolean) {
                if (fromUser) prefs.threshold = 0.9f - value / 100f
                drawSensitivity()
            }
            override fun onStartTrackingTouch(bar: SeekBar) {}
            override fun onStopTrackingTouch(bar: SeekBar) {}
        })
        drawSensitivity()
        drawAccount()
        handleIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIntent(intent)
    }

    override fun onResume() {
        super.onResume()
        handler.post(refresh)
    }

    override fun onPause() {
        handler.removeCallbacks(refresh)
        super.onPause()
    }

    /** jarvisapp://connect?url=... (new address), or the "Tap to start listening" notification after a restart. */
    private fun handleIntent(intent: Intent?) {
        val data = intent?.data
        if (intent?.action == Intent.ACTION_VIEW && data != null) {
            val address = ServerAddress.fromDeepLink(data.toString())
            if (address == null) {
                toast("That Jarvis link has no usable address.")
            } else {
                prefs.server = address
                server.setText(address)
                drawAccount()
                if (Live.running) startService(Intent(this, ListenService::class.java).setAction(ListenService.ACTION_RELOAD))
                toast("Jarvis address updated: ${Uri.parse(address).host}")
            }
        }
        if (intent?.getBooleanExtra(EXTRA_START, false) == true) {
            intent.removeExtra(EXTRA_START)
            startListening()
        }
    }

    private fun signIn() {
        val address = ServerAddress.normalize(server.text.toString())
        val code = pin.text.toString().trim()
        if (address == null) return toast("Enter Jarvis's address, like https://abc.ngrok-free.app")
        if (code.isEmpty()) return toast("Enter the PIN.")
        account.text = "Signing in..."
        Thread {
            val error = try {
                JarvisApi(prefs).signIn(address, code)
                null
            } catch (e: JarvisRefused) {
                e.message
            } catch (e: Exception) {
                "Couldn't reach Jarvis at $address (${e.message ?: e.javaClass.simpleName})."
            }
            runOnUiThread {
                if (error == null) {
                    pin.setText("")
                    server.setText(address)
                    toast("Signed in to Jarvis.")
                } else {
                    toast(error)
                }
                drawAccount(error)
            }
        }.start()
    }

    private fun startListening() {
        val needed = mutableListOf<String>()
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            needed.add(Manifest.permission.RECORD_AUDIO)
        }
        if (Build.VERSION.SDK_INT >= 33 &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            needed.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        if (needed.isNotEmpty()) {
            requestPermissions(needed.toTypedArray(), PERMISSIONS_REQUEST)
            return
        }
        prefs.listening = true
        startForegroundService(Intent(this, ListenService::class.java))
        askBatteryOnce()
    }

    private fun stopListening() {
        prefs.listening = false
        stopService(Intent(this, ListenService::class.java))
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, results)
        if (requestCode != PERMISSIONS_REQUEST) return
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            startListening() // notifications are optional; the microphone is not
        } else {
            toast("Jarvis needs the microphone to hear its name.")
        }
    }

    /** Asks once to be left out of battery optimisation, so Android does not stop the listening service. */
    @SuppressLint("BatteryLife")
    private fun askBatteryOnce() {
        val power = getSystemService(PowerManager::class.java)
        if (prefs.askedBattery || power.isIgnoringBatteryOptimizations(packageName)) return
        prefs.askedBattery = true
        try {
            startActivity(
                Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS).setData(Uri.parse("package:$packageName"))
            )
        } catch (e: Exception) {
            // some phones have no such screen
        }
    }

    private fun drawAccount(error: String? = null) {
        account.text = when {
            error != null -> error
            prefs.signedIn -> "Signed in to ${prefs.server}"
            prefs.server.isNotEmpty() -> "Not signed in yet."
            else -> "Enter Jarvis's address and PIN, then sign in."
        }
    }

    private fun drawSensitivity() {
        sensitivityLabel.text = "Wake sensitivity (wakes at a score of %.2f)".format(prefs.threshold)
    }

    private fun drawLive() {
        toggle.text = if (Live.running) "Stop listening" else "Start listening"
        status.text = if (Live.running) Live.status else "Not listening"
        val fresh = System.currentTimeMillis() - Live.noticeAt < 60_000
        notice.text = if (fresh) Live.lastNotice else ""
        val peak = if (Live.running) Live.peakScore else 0f
        scoreBar.progress = (peak * 100).toInt()
        scoreText.text = when {
            !Live.running -> "Start listening to test the wake word."
            peak >= prefs.threshold -> "Score %.2f: heard \"Hey Jarvis\"".format(peak)
            else -> "Score %.2f (needs %.2f)".format(peak, prefs.threshold)
        }
    }

    private fun toast(text: String) {
        Toast.makeText(this, text, Toast.LENGTH_LONG).show()
    }
}
