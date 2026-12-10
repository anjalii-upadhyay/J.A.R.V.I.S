package com.jarvis.assistant

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Path
import android.graphics.Rect
import android.os.Build
import android.os.Bundle
import android.view.Display
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicReference

/** What the screen shows right now: the app in front and everything visible in it. */
class ScreenSnapshot(val packageName: String, val nodes: List<UiNode>)

/** A screenshot that worked, or the reason it did not (Android's own code, see [JarvisAccessibilityService.screenshot]). */
class ShotResult(val bitmap: Bitmap?, val errorCode: Int)

/** How typing went: DONE, no text field on the screen, a password field (refused), or Android said no. */
enum class TypeOutcome { DONE, NO_FIELD, PASSWORD, REFUSED }

/**
 * The phone's hands and eyes for Jarvis (D165). Android starts this service only when I switch it on under
 * Accessibility; it does nothing by itself. [ScreenCommands] calls it when Jarvis sends a command: read the screen,
 * tap, type, swipe, press back or home, take a screenshot. It never listens to events beyond window changes.
 */
class JarvisAccessibilityService : AccessibilityService() {
    companion object {
        /** The running service, or null when the switch is off. */
        @Volatile
        var instance: JarvisAccessibilityService? = null

        private const val GESTURE_WAIT_S = 3L
        private const val SHOT_WAIT_S = 6L
    }

    private val shotThread = Executors.newSingleThreadExecutor { r -> Thread(r, "Jarvis screenshot").apply { isDaemon = true } }

    override fun onServiceConnected() {
        super.onServiceConnected()
        instance = this
    }

    override fun onUnbind(intent: Intent?): Boolean {
        instance = null
        return super.onUnbind(intent)
    }

    override fun onDestroy() {
        instance = null
        shotThread.shutdownNow()
        super.onDestroy()
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Nothing to react to: Jarvis only acts when a command arrives.
    }

    override fun onInterrupt() {}

    // ---- reading ----

    /** The package of the app in front, or "" when the screen cannot be read (locked, or switching apps). */
    fun foregroundPackage(): String = rootInActiveWindow?.packageName?.toString().orEmpty()

    /** Everything visible in the front window, top to bottom, at most [ScreenRules.MAX_NODES] items. */
    fun snapshot(): ScreenSnapshot? {
        val root = rootInActiveWindow ?: return null
        val nodes = ArrayList<UiNode>()
        walk(root) { node -> if (nodes.size < ScreenRules.MAX_NODES) toUi(node)?.let { nodes.add(it) } }
        return ScreenSnapshot(root.packageName?.toString().orEmpty(), nodes)
    }

    private fun toUi(node: AccessibilityNodeInfo): UiNode? {
        if (!node.isVisibleToUser) return null
        val hint = Build.VERSION.SDK_INT >= 26 && node.isShowingHintText
        // a message being written may be long (up to what Jarvis can type); everything else is cut short
        val text = if (hint) "" else node.text?.toString()?.trim().orEmpty().take(if (node.isEditable) ScreenRules.MAX_TYPED_CHARS else 300)
        val desc = node.contentDescription?.toString()?.trim().orEmpty()
        if (text.isEmpty() && desc.isEmpty() && !node.isClickable && !node.isEditable) return null
        val bounds = Rect()
        node.getBoundsInScreen(bounds)
        return UiNode(
            text = text,
            desc = desc.take(200),
            id = node.viewIdResourceName?.substringAfter(":id/").orEmpty(),
            clickable = node.isClickable,
            editable = node.isEditable,
            focused = node.isFocused,
            hint = hint,
            left = bounds.left, top = bounds.top, right = bounds.right, bottom = bounds.bottom,
        )
    }

    /** Visits every node of the tree, parents before children. */
    private fun walk(node: AccessibilityNodeInfo, visit: (AccessibilityNodeInfo) -> Unit) {
        visit(node)
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            walk(child, visit)
        }
    }

    // ---- acting ----

    /** Taps the first node whose text or description is [text] (exact matches first); [index] picks a later one. */
    fun tapText(text: String, index: Int): Boolean = tapWhere(index) { ScreenRules.match(it, text) }

    /** Taps the node whose view id is [id]. */
    fun tapId(id: String, index: Int): Boolean {
        val wanted = id.trim().substringAfter(":id/")
        if (wanted.isEmpty()) return false
        return tapWhere(index) { if (it.id == wanted) 2 else 0 }
    }

    private fun tapWhere(index: Int, score: (UiNode) -> Int): Boolean {
        val root = rootInActiveWindow ?: return false
        val found = ArrayList<Triple<AccessibilityNodeInfo, UiNode, Int>>()
        walk(root) { node ->
            val ui = toUi(node)
            val s = if (ui == null) 0 else score(ui)
            if (ui != null && s > 0) found.add(Triple(node, ui, s))
        }
        val ordered = found.sortedWith(compareBy({ -it.third }, { it.second.top }, { it.second.left }))
        val chosen = ordered.getOrNull(index.coerceAtLeast(0)) ?: return false
        return click(chosen.first, chosen.second)
    }

    /** A click on the node or its nearest clickable parent; a tap on its centre when nothing in the chain is clickable. */
    private fun click(node: AccessibilityNodeInfo, ui: UiNode): Boolean {
        var current: AccessibilityNodeInfo? = node
        var depth = 0
        while (current != null && depth < 6) {
            if (current.isClickable && current.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true
            current = current.parent
            depth++
        }
        return tapAt(ui.centerX, ui.centerY)
    }

    /** A finger tap at screen coordinates. */
    fun tapAt(x: Int, y: Int): Boolean {
        val path = Path().apply { moveTo(x.toFloat(), y.toFloat()) }
        return gesture(path, 60)
    }

    /** A swipe from (x1, y1) to (x2, y2). */
    fun swipe(x1: Int, y1: Int, x2: Int, y2: Int): Boolean {
        val path = Path().apply {
            moveTo(x1.toFloat(), y1.toFloat())
            lineTo(x2.toFloat(), y2.toFloat())
        }
        return gesture(path, 350)
    }

    private fun gesture(path: Path, durationMs: Long): Boolean {
        val finished = CountDownLatch(1)
        val worked = AtomicBoolean(false)
        val description = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, durationMs))
            .build()
        val sent = dispatchGesture(description, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                worked.set(true)
                finished.countDown()
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                finished.countDown()
            }
        }, null)
        if (!sent) return false
        finished.await(GESTURE_WAIT_S, TimeUnit.SECONDS)
        return worked.get()
    }

    /**
     * Puts [text] in the field with the keyboard cursor, or else the first editable field on the screen, replacing what
     * was there ("" clears it). Never into a password field.
     */
    fun typeText(text: String): TypeOutcome {
        val root = rootInActiveWindow ?: return TypeOutcome.NO_FIELD
        var target: AccessibilityNodeInfo? = root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT)?.takeIf { it.isEditable }
        if (target == null) walk(root) { node -> if (target == null && node.isEditable && node.isVisibleToUser) target = node }
        val field = target ?: return TypeOutcome.NO_FIELD
        if (field.isPassword) return TypeOutcome.PASSWORD
        val arguments = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        return if (field.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, arguments)) TypeOutcome.DONE else TypeOutcome.REFUSED
    }

    /** Back, home or recents. */
    fun press(button: String): Boolean = when (button) {
        "back" -> performGlobalAction(GLOBAL_ACTION_BACK)
        "home" -> performGlobalAction(GLOBAL_ACTION_HOME)
        "recents" -> performGlobalAction(GLOBAL_ACTION_RECENTS)
        else -> false
    }

    // ---- seeing ----

    /**
     * A screenshot of the whole screen (Android 11+). Android allows one every few seconds and refuses windows an app
     * marked secure (banking apps, some video apps): then [ShotResult.bitmap] is null and [ShotResult.errorCode] says why.
     */
    fun screenshot(): ShotResult {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return ShotResult(null, -1)
        val finished = CountDownLatch(1)
        val picture = AtomicReference<Bitmap?>()
        val error = AtomicInteger(0)
        takeScreenshot(Display.DEFAULT_DISPLAY, shotThread, object : TakeScreenshotCallback {
            override fun onSuccess(screenshot: ScreenshotResult) {
                try {
                    val hardware = Bitmap.wrapHardwareBuffer(screenshot.hardwareBuffer, screenshot.colorSpace)
                    picture.set(hardware?.copy(Bitmap.Config.ARGB_8888, false))
                    hardware?.recycle()
                } finally {
                    screenshot.hardwareBuffer.close()
                    finished.countDown()
                }
            }

            override fun onFailure(errorCode: Int) {
                error.set(errorCode)
                finished.countDown()
            }
        })
        finished.await(SHOT_WAIT_S, TimeUnit.SECONDS)
        return ShotResult(picture.get(), error.get())
    }
}
