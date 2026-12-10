package com.jarvis.assistant

import android.app.KeyguardManager
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.provider.Settings
import android.util.Base64
import org.json.JSONObject
import java.io.ByteArrayOutputStream

/**
 * The screen commands of the phone link (D165): read the screen, take a screenshot, open an app, press back/home/recents,
 * tap, type and scroll. They work through [JarvisAccessibilityService]. Every one refuses while the phone is locked, and
 * looking at or touching a money, password or settings app is refused ([ScreenRules.isSensitive]) whatever Jarvis asked.
 * Which messages to read and what to send is decided on the laptop; this class only does single, plain steps.
 */
class ScreenCommands(context: Context) {
    companion object {
        private val NAMES = setOf("screen", "screenshot", "open_app", "back", "home", "recents", "tap", "type", "scroll")
        private const val SETTLE_MS = 350L // let the screen redraw before the answer goes back
        private const val JPEG_QUALITY = 70

        fun handles(cmd: String): Boolean = cmd in NAMES
    }

    private val app: Context = context.applicationContext
    private val keyguard: KeyguardManager? = app.getSystemService(Context.KEYGUARD_SERVICE) as? KeyguardManager

    fun run(cmd: String, args: JSONObject): PhoneResult {
        if (cmd == "open_app") return openApp(args)
        val service = JarvisAccessibilityService.instance ?: return PhoneResult.failure(PhoneText.NEED_ACCESSIBILITY)
        if (keyguard?.isKeyguardLocked == true) return PhoneResult.failure(PhoneText.LOCKED)
        return when (cmd) {
            "back", "home", "recents" -> press(service, cmd)
            else -> {
                val front = service.foregroundPackage()
                if (ScreenRules.isSensitive(front)) {
                    PhoneResult.failure(PhoneText.SENSITIVE)
                } else {
                    when (cmd) {
                        "screen" -> screen(service)
                        "screenshot" -> screenshot(service)
                        "tap" -> tap(service, args)
                        "type" -> type(service, args)
                        "scroll" -> scroll(service, args)
                        else -> PhoneResult.failure("I don't know that phone command.")
                    }
                }
            }
        }
    }

    private fun press(service: JarvisAccessibilityService, button: String): PhoneResult {
        if (!service.press(button)) return PhoneResult.failure(PhoneText.GESTURE_FAILED)
        settle()
        return PhoneResult.success(JSONObject().put("pressed", button))
    }

    // ---- looking ----

    private fun screen(service: JarvisAccessibilityService): PhoneResult {
        val shot = service.snapshot() ?: return PhoneResult.failure(PhoneText.NO_SCREEN)
        if (ScreenRules.isSensitive(shot.packageName)) return PhoneResult.failure(PhoneText.SENSITIVE)
        val metrics = app.resources.displayMetrics
        return PhoneResult.success(
            JSONObject()
                .put("package", shot.packageName)
                .put("w", metrics.widthPixels)
                .put("h", metrics.heightPixels)
                .put("nodes", ScreenRules.nodesJson(shot.nodes))
        )
    }

    private fun screenshot(service: JarvisAccessibilityService): PhoneResult {
        val result = service.screenshot()
        val bitmap = result.bitmap
        if (bitmap == null) {
            return PhoneResult.failure(
                when (result.errorCode) {
                    -1 -> PhoneText.TOO_OLD_FOR_SHOT
                    3 -> PhoneText.SHOT_TOO_SOON
                    else -> PhoneText.NO_SHOT
                }
            )
        }
        // A sensitive app may have come to the front while the picture was taken: look again before sending it.
        if (ScreenRules.isSensitive(service.foregroundPackage())) {
            bitmap.recycle()
            return PhoneResult.failure(PhoneText.SENSITIVE)
        }
        val (w, h) = ScreenRules.scaledSize(bitmap.width, bitmap.height)
        val scaled = if (w == bitmap.width && h == bitmap.height) bitmap else Bitmap.createScaledBitmap(bitmap, w, h, true)
        val jpeg = ByteArrayOutputStream()
        scaled.compress(Bitmap.CompressFormat.JPEG, JPEG_QUALITY, jpeg)
        if (scaled !== bitmap) scaled.recycle()
        bitmap.recycle()
        return PhoneResult.success(
            JSONObject()
                .put("w", w)
                .put("h", h)
                .put("image", Base64.encodeToString(jpeg.toByteArray(), Base64.NO_WRAP))
        )
    }

    // ---- touching ----

    private fun tap(service: JarvisAccessibilityService, args: JSONObject): PhoneResult {
        val text = PhoneProtocol.text(args, "text", 200)
        val id = PhoneProtocol.text(args, "id", 120)
        val x = PhoneProtocol.intArg(args, "x")
        val y = PhoneProtocol.intArg(args, "y")
        val index = PhoneProtocol.index(args)
        val worked = when {
            text.isNotEmpty() -> service.tapText(text, index)
            id.isNotEmpty() -> service.tapId(id, index)
            x != null && y != null -> {
                val metrics = app.resources.displayMetrics
                if (x !in 0..metrics.widthPixels || y !in 0..metrics.heightPixels) {
                    return PhoneResult.failure(PhoneText.NO_TARGET)
                }
                service.tapAt(x, y).also { if (!it) return PhoneResult.failure(PhoneText.GESTURE_FAILED) }
            }
            else -> return PhoneResult.failure("Tell me what to tap: some text on the screen, or a spot.")
        }
        if (!worked) return PhoneResult.failure(PhoneText.NO_TARGET)
        settle()
        return PhoneResult.success(JSONObject().put("tapped", true))
    }

    private fun type(service: JarvisAccessibilityService, args: JSONObject): PhoneResult {
        val text = PhoneProtocol.typed(args, "text", ScreenRules.MAX_TYPED_CHARS)
        return when (service.typeText(text)) {
            TypeOutcome.DONE -> {
                settle()
                PhoneResult.success(JSONObject().put("typed", text.length))
            }
            TypeOutcome.NO_FIELD -> PhoneResult.failure(PhoneText.NO_FIELD)
            TypeOutcome.PASSWORD -> PhoneResult.failure(PhoneText.PASSWORD_FIELD)
            TypeOutcome.REFUSED -> PhoneResult.failure(PhoneText.TYPE_REFUSED)
        }
    }

    private fun scroll(service: JarvisAccessibilityService, args: JSONObject): PhoneResult {
        val metrics = app.resources.displayMetrics
        val swipe = ScreenRules.swipe(PhoneProtocol.text(args, "direction", 10), metrics.widthPixels, metrics.heightPixels)
            ?: return PhoneResult.failure("Scroll up, down, left or right.")
        if (!service.swipe(swipe[0], swipe[1], swipe[2], swipe[3])) return PhoneResult.failure(PhoneText.GESTURE_FAILED)
        settle()
        return PhoneResult.success(JSONObject().put("scrolled", true))
    }

    // ---- opening an app ----

    /** Opens the installed app a spoken name means. Allowed even for sensitive apps (opening is not looking or touching). */
    private fun openApp(args: JSONObject): PhoneResult {
        val name = PhoneProtocol.text(args, "name", 80)
        if (name.isEmpty()) return PhoneResult.failure("Tell me which app to open.")
        if (keyguard?.isKeyguardLocked == true) return PhoneResult.failure(PhoneText.LOCKED)
        val service = JarvisAccessibilityService.instance
        // Android may refuse to start an app from the background unless "Display over other apps" is on. With the
        // accessibility service on it often works anyway, so that case is tried and checked below.
        val overlay = Settings.canDrawOverlays(app)
        if (service == null && !overlay) return PhoneResult.failure(PhoneText.NEED_OVERLAY)

        val pm = app.packageManager
        val launcher = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val apps = pm.queryIntentActivities(launcher, 0).map { it.loadLabel(pm).toString() to it.activityInfo.packageName }
        val found = ScreenRules.bestApp(name, apps) ?: return PhoneResult.failure("I couldn't find an app called $name on the phone.")
        val intent = pm.getLaunchIntentForPackage(found.second)
            ?: return PhoneResult.failure("I couldn't open ${found.first}.")
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
        (service ?: app).startActivity(intent)
        Thread.sleep(900) // the app needs a moment to draw before the laptop looks at it
        if (service != null && !overlay) {
            // Without the overlay permission a refused start is silent: say so when the app never came to the front.
            var front = service.foregroundPackage()
            var waited = 0
            while (front != found.second && waited < 6) {
                Thread.sleep(400)
                front = service.foregroundPackage()
                waited++
            }
            if (front != found.second) return PhoneResult.failure(PhoneText.NEED_OVERLAY)
        }
        return PhoneResult.success(JSONObject().put("app", found.first).put("package", found.second))
    }

    private fun settle() {
        try {
            Thread.sleep(SETTLE_MS)
        } catch (e: InterruptedException) {
            Thread.currentThread().interrupt()
        }
    }
}
