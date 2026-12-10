package com.jarvis.assistant

import org.json.JSONArray
import org.json.JSONObject

/** One thing on the phone's screen, as the accessibility service sees it. [hint] means the field is empty and [text] is empty too. */
data class UiNode(
    val text: String,
    val desc: String,
    val id: String,
    val clickable: Boolean,
    val editable: Boolean,
    val focused: Boolean,
    val hint: Boolean,
    val left: Int,
    val top: Int,
    val right: Int,
    val bottom: Int,
) {
    val centerX: Int get() = (left + right) / 2
    val centerY: Int get() = (top + bottom) / 2
}

/**
 * The pure rules of screen control (D165): which apps Jarvis never looks at or touches, how a spoken app name finds an
 * installed app, how a tap target matches, which way a swipe goes, and how the screen is written for the laptop.
 * No Android classes here, so these run in plain JVM tests.
 */
object ScreenRules {
    const val MAX_NODES = 250
    const val MAX_IMAGE_EDGE = 1600
    const val MAX_TYPED_CHARS = 2000

    /** Parts of a package name that mean money or passwords. Looking or typing there is refused, whatever was asked. */
    private val SENSITIVE_PARTS = listOf(
        "bank", "upi", "paisa", "phonepe", "paytm", "bhim", "wallet", "paypal", "razorpay",
        "authenticator", "keepass", "bitwarden", "1password", "lastpass", "passwordmanager",
    )

    /** Whole packages that are refused too: the system settings and the installer can do damage with one tap. */
    private val SENSITIVE_PACKAGES = setOf(
        "com.android.settings", "com.android.packageinstaller", "com.google.android.packageinstaller",
        "com.android.permissioncontroller", "com.google.android.permissioncontroller",
    )

    fun isSensitive(packageName: String): Boolean {
        val name = packageName.lowercase()
        return name in SENSITIVE_PACKAGES || SENSITIVE_PARTS.any { it in name }
    }

    /** Letters and digits only, lower case: "What's App" and "whatsapp" are the same name. */
    fun normalise(text: String): String = text.lowercase().filter { it.isLetterOrDigit() }

    /**
     * The installed app a spoken name means, from (label, package) pairs: an exact label, else one that starts with
     * it, else one that contains it, else a label inside the spoken words. The shortest label wins a tie, so
     * "WhatsApp" beats "WhatsApp Business". Null when nothing fits.
     */
    fun bestApp(query: String, apps: List<Pair<String, String>>): Pair<String, String>? {
        val wanted = normalise(query)
        if (wanted.isEmpty()) return null

        fun rank(label: String): Int {
            val have = normalise(label)
            return when {
                have.isEmpty() -> 0
                have == wanted -> 4
                have.startsWith(wanted) -> 3
                have.contains(wanted) -> 2
                have.length >= 3 && wanted.contains(have) -> 1
                else -> 0
            }
        }
        return apps.filter { rank(it.first) > 0 }
            .maxWithOrNull(compareBy<Pair<String, String>>({ rank(it.first) }, { -it.first.length }))
    }

    /** 2 when the node's text or description is exactly [query] (ignoring case), 1 when it contains it, else 0. */
    fun match(node: UiNode, query: String): Int {
        val wanted = query.trim().lowercase()
        if (wanted.isEmpty()) return 0
        val text = node.text.trim().lowercase()
        val desc = node.desc.trim().lowercase()
        return when {
            text == wanted || desc == wanted -> 2
            text.contains(wanted) || desc.contains(wanted) -> 1
            else -> 0
        }
    }

    /** The nodes that fit [query], exact matches first, each group top to bottom. */
    fun findByText(nodes: List<UiNode>, query: String): List<UiNode> =
        nodes.map { it to match(it, query) }.filter { it.second > 0 }
            .sortedWith(compareBy({ -it.second }, { it.first.top }, { it.first.left })).map { it.first }

    /** The nodes whose view id is [id] (the part after ":id/"). */
    fun findById(nodes: List<UiNode>, id: String): List<UiNode> {
        val wanted = id.trim().substringAfter(":id/")
        return if (wanted.isEmpty()) emptyList() else nodes.filter { it.id == wanted }
    }

    /**
     * A swipe for "scroll [direction]" on a screen [width] by [height]: (x1, y1, x2, y2). "down" shows what is lower, so
     * the finger moves up. Null for a direction that is not up, down, left or right.
     */
    fun swipe(direction: String, width: Int, height: Int): IntArray? {
        val cx = width / 2
        val cy = height / 2
        return when (direction.trim().lowercase()) {
            "down" -> intArrayOf(cx, height * 72 / 100, cx, height * 28 / 100)
            "up" -> intArrayOf(cx, height * 28 / 100, cx, height * 72 / 100)
            "right" -> intArrayOf(width * 80 / 100, cy, width * 20 / 100, cy)
            "left" -> intArrayOf(width * 20 / 100, cy, width * 80 / 100, cy)
            else -> null
        }
    }

    /** The picture size for a screenshot sent to Jarvis: the long edge at most [maxEdge], never larger than the screen. */
    fun scaledSize(width: Int, height: Int, maxEdge: Int = MAX_IMAGE_EDGE): Pair<Int, Int> {
        val longest = maxOf(width, height)
        if (longest <= maxEdge || longest <= 0) return width to height
        val scale = maxEdge.toDouble() / longest
        return maxOf(1, Math.round(width * scale).toInt()) to maxOf(1, Math.round(height * scale).toInt())
    }

    /** The screen as one JSON array for the laptop; empty fields are left out to keep it small. */
    fun nodesJson(nodes: List<UiNode>): String {
        val list = JSONArray()
        for (node in nodes.take(MAX_NODES)) {
            val item = JSONObject()
            if (node.text.isNotEmpty()) item.put("t", node.text)
            if (node.desc.isNotEmpty()) item.put("d", node.desc)
            if (node.id.isNotEmpty()) item.put("i", node.id)
            if (node.clickable) item.put("c", 1)
            if (node.editable) item.put("e", 1)
            if (node.focused) item.put("f", 1)
            if (node.hint) item.put("h", 1)
            item.put("b", JSONArray(listOf(node.left, node.top, node.right, node.bottom)))
            list.put(item)
        }
        return list.toString()
    }
}
