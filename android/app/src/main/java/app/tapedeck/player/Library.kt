package app.tapedeck.player

import android.content.Context
import android.util.Log
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.Base64
import java.util.UUID
import java.util.zip.Inflater
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject

const val DEFAULT_ACCENT = "#4592a2"

data class Song(
    val videoId: String,
    val title: String,
    val channel: String,
    val seconds: Int,
) {
    val watchUrl: String get() = "https://www.youtube.com/watch?v=$videoId"
    val musicUrl: String get() = "https://music.youtube.com/watch?v=$videoId"
    val thumbnail: String get() = "https://i.ytimg.com/vi/$videoId/mqdefault.jpg"
}

data class Category(
    val id: String,
    val title: String,
    val subtitle: String,
    val shareId: String,
    val songs: List<Song>,
)

/** "3:45", or "1:02:05" for long ones. */
fun formatTime(milliseconds: Long): String {
    val seconds = (milliseconds.coerceAtLeast(0L) / 1000L).toInt()
    val hours = seconds / 3600
    val minutes = seconds % 3600 / 60
    val rest = seconds % 60
    return if (hours > 0) "%d:%02d:%02d".format(hours, minutes, rest) else "%d:%02d".format(minutes, rest)
}

/** A song's length, or a placeholder while it isn't known. */
fun formatDuration(seconds: Int): String = if (seconds <= 0) "–:––" else formatTime(seconds * 1000L)

fun formatBytes(bytes: Long): String = when {
    bytes >= 1L shl 30 -> "%.1f GB".format(bytes / (1L shl 30).toDouble())
    bytes >= 1L shl 20 -> "${bytes shr 20} MB"
    else -> "${bytes shr 10} KB"
}

fun formatTotal(seconds: Int): String {
    val minutes = (seconds + 30) / 60
    return if (minutes >= 60) "${minutes / 60} h ${minutes % 60} min" else "$minutes min"
}

fun songCount(count: Int): String = if (count == 1) "1 song" else "$count songs"

/** "#4592a2" from "4592A2", "#4592a2" or "#49a"; null if it isn't a color. */
fun normalizeHex(text: String): String? {
    val digits = text.trim().removePrefix("#").lowercase()
    if (!digits.all { it in '0'..'9' || it in 'a'..'f' }) return null
    return when (digits.length) {
        6 -> "#$digits"
        3 -> "#" + digits.map { "$it$it" }.joinToString("")
        else -> null
    }
}

fun formatSpeed(bytesPerSecond: Double): String = "%.1f MB/s".format(bytesPerSecond / (1 shl 20))

/** "12 songs, 47 min", saying "at least" while some lengths aren't known. */
fun summary(songs: List<Song>): String {
    val known = songs.filter { it.seconds > 0 }
    val total = known.sumOf { it.seconds }
    if (total < 60) return songCount(songs.size)
    val atLeast = if (known.size < songs.size) "at least " else ""
    return "${songCount(songs.size)}, $atLeast${formatTotal(total)}"
}

/** YouTube links in text someone pasted or shared: videos (one or many) or a playlist. */
object Links {
    private val VIDEO = Regex("(?:[?&]v=|youtu\\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")
    private val LIST = Regex("[?&]list=([A-Za-z0-9_-]{2,80})")

    fun videoId(text: String?): String? = text?.let { VIDEO.find(it)?.groupValues?.get(1) }

    /** Every video in the text, in order, once each. */
    fun videoIds(text: String): List<String> = VIDEO.findAll(text).map { it.groupValues[1] }.distinct().toList()

    /** A playlist the text links to (not a Mix, which YouTube makes anew each time). */
    fun playlistId(text: String): String? =
        LIST.find(text)?.groupValues?.get(1)?.takeUnless { it.startsWith("RD") }

    fun isYouTube(text: String): Boolean =
        Regex("(?:youtube\\.com|youtu\\.be)/", RegexOption.IGNORE_CASE).containsMatchIn(text)
}

/** Codes from the computer app: a whole library, or one shared category. */
object Codes {
    private const val SHARE_PREFIX = "bpb:1:"
    private const val LIBRARY_PREFIX = "bpb:lib:1:"
    private const val MAX_BYTES = 4_000_000
    private val VIDEO_ID = Regex("[A-Za-z0-9_-]{11}")
    private val SHARE_ID = Regex("[0-9a-f]{12}")
    private val BODY = Regex("[A-Za-z0-9_-]+")
    val COLOR = Regex("#[0-9a-fA-F]{6}")

    class Parsed(val categories: List<Category>, val accent: String?)

    // Codes made before BPB's rename (it was called Tapedeck) still work.
    private val LEGACY = listOf("tapedeck:lib:1:" to LIBRARY_PREFIX, "tapedeck:1:" to SHARE_PREFIX)

    fun read(text: String): Parsed? {
        var compact = text.filterNot { it.isWhitespace() }  // chat apps sometimes wrap long codes
        for ((old, new) in LEGACY) {
            if (compact.startsWith(old, ignoreCase = true)) compact = new + compact.substring(old.length)
        }
        unpack(compact, LIBRARY_PREFIX)?.let { json ->
            val list = json.optJSONArray("c") ?: return null
            val categories = (0 until minOf(list.length(), 500)).mapNotNull { index ->
                list.optJSONObject(index)?.let { category(it, full = true) }
            }
            return Parsed(categories, json.optString("a", "").takeIf { COLOR.matches(it) })
        }
        unpack(compact, SHARE_PREFIX)?.let { json ->
            return Parsed(listOf(category(json, full = false)), null)
        }
        return null
    }

    /** The JSON inside a library code (what syncing keeps as the last sync's library). */
    fun libraryJson(text: String): JSONObject? {
        var compact = text.filterNot { it.isWhitespace() }
        for ((old, new) in LEGACY) {
            if (compact.startsWith(old, ignoreCase = true)) compact = new + compact.substring(old.length)
        }
        return unpack(compact, LIBRARY_PREFIX)
    }

    /** Categories in a library code's JSON shape, for syncing. */
    fun toJson(categories: List<Category>): JSONObject {
        val list = JSONArray()
        for (category in categories) {
            val songs = JSONArray()
            for (song in category.songs) {
                songs.put(JSONArray().put(song.videoId).put(song.seconds).put(song.title).put(song.channel))
            }
            list.put(JSONObject().put("i", category.shareId).put("n", category.title)
                .put("d", category.subtitle).put("s", songs))
        }
        return JSONObject().put("c", list)
    }

    private fun unpack(compact: String, prefix: String): JSONObject? {
        if (!compact.startsWith(prefix, ignoreCase = true)) return null
        val body = compact.substring(prefix.length)
        if (!BODY.matches(body)) return null
        return try {
            val inflater = Inflater()
            inflater.setInput(Base64.getUrlDecoder().decode(body))
            val out = ByteArrayOutputStream()
            val buffer = ByteArray(16_384)
            try {
                while (!inflater.finished()) {
                    val count = inflater.inflate(buffer)
                    if (count == 0 && (inflater.needsInput() || inflater.needsDictionary())) return null
                    out.write(buffer, 0, count)
                    if (out.size() > MAX_BYTES) return null
                }
            } finally {
                inflater.end()
            }
            JSONObject(String(out.toByteArray(), Charsets.UTF_8))
        } catch (e: Exception) {
            null
        }
    }

    // Share codes carry renamed titles only; library codes carry every title and channel.
    private fun category(json: JSONObject, full: Boolean): Category {
        val items = json.optJSONArray("s") ?: JSONArray()
        val seen = HashSet<String>()
        val songs = ArrayList<Song>()
        for (index in 0 until minOf(items.length(), 5000)) {
            val item = when (val raw = items.opt(index)) {
                is JSONArray -> raw
                is String -> JSONArray().put(raw)
                else -> continue
            }
            val videoId = item.optString(0, "")
            if (!VIDEO_ID.matches(videoId) || !seen.add(videoId)) continue
            val seconds = item.optInt(1, 0).takeIf { it in 1 until 360_000 } ?: 0
            val title = item.optString(2, "").trim().take(200)
            val channel = if (full) item.optString(3, "").trim().take(120) else ""
            songs.add(Song(videoId, title, channel, seconds))
        }
        val shareId = json.optString("i", "")
        return Category(
            id = UUID.randomUUID().toString().replace("-", "").take(12),
            title = json.optString("n", "").trim().take(80).ifEmpty { "Shared playlist" },
            subtitle = json.optString("d", "").trim().take(140),
            shareId = if (SHARE_ID.matches(shareId)) shareId else "",
            songs = songs,
        )
    }
}

/** The phone's library, kept in one JSON file. Changes publish through [categories]. */
class LibraryStore(context: Context) {
    private val file = File(context.filesDir, "library.json")
    private val _categories = MutableStateFlow<List<Category>>(emptyList())
    val categories: StateFlow<List<Category>> = _categories.asStateFlow()
    private val _accent = MutableStateFlow(DEFAULT_ACCENT)
    val accent: StateFlow<String> = _accent.asStateFlow()

    /** On: importing from the computer brings its accent color along. Picking one here turns it off. */
    private val _matchComputer = MutableStateFlow(true)
    val matchComputer: StateFlow<Boolean> = _matchComputer.asStateFlow()
    private var computerAccent: String? = null

    class ImportResult(val added: Int, val updated: Int)

    // The library as both sides had it after the last sync with the computer: what tells a song
    // added here apart from one removed there (see the computer's sync_libraries).
    private val baseFile = File(context.filesDir, "sync_base.json")

    init {
        load()
    }

    /** Songs added on this phone go to the top of each chosen category (skipped where it has them). */
    @Synchronized
    fun addSongs(categoryIds: Collection<String>, songs: List<Song>): Int {
        val chosen = categoryIds.toSet()
        var added = 0
        _categories.value = _categories.value.map { category ->
            if (category.id !in chosen) return@map category
            val present = category.songs.mapTo(HashSet()) { it.videoId }
            val new = songs.distinctBy { it.videoId }.filter { it.videoId !in present }
            added += new.size
            category.copy(songs = new + category.songs)
        }
        save()
        return added
    }

    @Synchronized
    fun addCategory(title: String): Category {
        val category = Category(UUID.randomUUID().toString(), title.trim().take(80).ifEmpty { "New category" }, "",
            UUID.randomUUID().toString().replace("-", "").take(12), emptyList())
        _categories.value = _categories.value + category
        save()
        return category
    }

    /** Lengths for songs that arrived without one. */
    @Synchronized
    fun setLengths(found: Map<String, Int>) {
        if (found.isEmpty()) return
        _categories.value = _categories.value.map { category ->
            category.copy(songs = category.songs.map { song ->
                val seconds = found[song.videoId]
                if (seconds != null && seconds > 0 && song.seconds <= 0) song.copy(seconds = seconds) else song
            })
        }
        save()
    }

    fun missingLengths(): List<String> =
        _categories.value.flatMap { category -> category.songs.filter { it.seconds <= 0 }.map { it.videoId } }.distinct()

    /** What syncing sends: this library, and the last sync's (null before the first). */
    @Synchronized
    fun syncRequest(): JSONObject {
        val base = try {
            if (baseFile.exists()) JSONObject(baseFile.readText()) else null
        } catch (e: Exception) {
            null  // damaged: this sync only adds, like the first
        }
        return JSONObject().put("library", Codes.toJson(_categories.value)).put("base", base ?: JSONObject.NULL)
    }

    /**
     * After syncing: the computer's merged library becomes this one, and the last sync's. Ids
     * stay where categories match, so nothing on screen jumps.
     */
    @Synchronized
    fun applySync(code: String) {
        val parsed = Codes.read(code) ?: throw IllegalStateException("Your computer's answer was damaged. Sync again.")
        val json = Codes.libraryJson(code) ?: throw IllegalStateException("Your computer's answer was damaged. Sync again.")
        val ids = _categories.value.filter { it.shareId.isNotEmpty() }.associate { it.shareId to it.id }
        _categories.value = parsed.categories.map { category -> ids[category.shareId]?.let { category.copy(id = it) } ?: category }
        parsed.accent?.let { color ->
            computerAccent = color.lowercase()
            if (_matchComputer.value) _accent.value = color.lowercase()
        }
        save()
        try {
            val temp = File(baseFile.parentFile, "sync_base.json.tmp")
            temp.writeText(json.toString())
            if (!temp.renameTo(baseFile)) {
                baseFile.delete()
                temp.renameTo(baseFile)
            }
        } catch (e: IOException) {
            baseFile.delete()  // without it the next sync only adds: nothing is lost
        }
    }

    /** Adds the code's categories; ones that came from the same computer category are updated to match. */
    @Synchronized
    fun importCode(text: String): ImportResult {
        val parsed = Codes.read(text)
            ?: throw IllegalArgumentException("That code is incomplete or damaged. Copy it again, all of it.")
        if (parsed.categories.all { it.songs.isEmpty() }) {
            throw IllegalArgumentException("That code has no songs in it.")
        }
        val list = _categories.value.toMutableList()
        var added = 0
        var updated = 0
        for (incoming in parsed.categories) {
            val index = if (incoming.shareId.isEmpty()) -1 else list.indexOfFirst { it.shareId == incoming.shareId }
            if (index < 0) {
                list.add(incoming)
                added += 1
                continue
            }
            val known = list[index].songs.associateBy { it.videoId }
            val songs = incoming.songs.map { song ->
                val old = known[song.videoId]
                if (old != null && song.title.isEmpty()) song.copy(title = old.title, channel = old.channel) else song
            }
            list[index] = list[index].copy(title = incoming.title, subtitle = incoming.subtitle, songs = songs)
            updated += 1
        }
        parsed.accent?.let { color ->
            computerAccent = color.lowercase()
            if (_matchComputer.value) _accent.value = color.lowercase()
        }
        _categories.value = list
        save()
        return ImportResult(added, updated)
    }

    /** Your own accent color, from Settings. */
    @Synchronized
    fun setAccent(hex: String) {
        if (!Codes.COLOR.matches(hex)) return
        _accent.value = hex.lowercase()
        _matchComputer.value = false
        save()
    }

    @Synchronized
    fun setMatchComputer(on: Boolean) {
        _matchComputer.value = on
        if (on) computerAccent?.let { _accent.value = it }
        save()
    }

    @Synchronized
    fun resetAccent() {
        _accent.value = DEFAULT_ACCENT
        _matchComputer.value = false
        save()
    }

    @Synchronized
    fun renameCategory(id: String, title: String) {
        val name = title.trim().take(80)
        if (name.isEmpty()) return
        _categories.value = _categories.value.map { if (it.id == id) it.copy(title = name) else it }
        save()
    }

    @Synchronized
    fun deleteCategory(id: String) {
        _categories.value = _categories.value.filterNot { it.id == id }
        save()
    }

    @Synchronized
    fun removeSong(categoryId: String, videoId: String) {
        _categories.value = _categories.value.map { category ->
            if (category.id == categoryId) category.copy(songs = category.songs.filterNot { it.videoId == videoId })
            else category
        }
        save()
    }

    /** Songs from share codes arrive without titles; these get looked up. */
    fun missingDetails(): List<String> =
        _categories.value.flatMap { category -> category.songs.filter { it.title.isEmpty() }.map { it.videoId } }.distinct()

    @Synchronized
    fun fillIn(found: Map<String, Pair<String, String>>) {
        if (found.isEmpty()) return
        _categories.value = _categories.value.map { category ->
            category.copy(songs = category.songs.map { song ->
                val details = found[song.videoId]
                if (details != null && song.title.isEmpty()) song.copy(title = details.first, channel = details.second)
                else song
            })
        }
        save()
    }

    private fun load() {
        val temp = File(file.parentFile, "library.json.tmp")
        if (!file.exists() && temp.exists()) temp.renameTo(file)  // a save cut short between its two steps
        if (!file.exists()) return
        try {
            val json = JSONObject(file.readText())
            json.optString("accent", "").takeIf { Codes.COLOR.matches(it) }?.let { _accent.value = it }
            json.optString("computer_accent", "").takeIf { Codes.COLOR.matches(it) }?.let { computerAccent = it }
            _matchComputer.value = json.optBoolean("match_computer", true)
            val list = json.optJSONArray("categories") ?: return
            val categories = ArrayList<Category>()
            for (index in 0 until list.length()) {
                val item = list.optJSONObject(index) ?: continue
                val items = item.optJSONArray("songs") ?: JSONArray()
                val songs = ArrayList<Song>()
                for (position in 0 until items.length()) {
                    val song = items.optJSONArray(position) ?: continue
                    songs.add(Song(song.optString(0, ""), song.optString(2, ""), song.optString(3, ""), song.optInt(1, 0)))
                }
                categories.add(Category(item.optString("id", ""), item.optString("title", ""),
                    item.optString("subtitle", ""), item.optString("share_id", ""), songs))
            }
            _categories.value = categories
        } catch (e: Exception) {
            // Keep the unreadable file for a look later, and start fresh rather than crash.
            file.renameTo(File(file.parentFile, "library.broken.json"))
        }
    }

    private fun save() {
        val list = JSONArray()
        for (category in _categories.value) {
            val songs = JSONArray()
            for (song in category.songs) {
                songs.put(JSONArray().put(song.videoId).put(song.seconds).put(song.title).put(song.channel))
            }
            list.put(JSONObject().put("id", category.id).put("title", category.title)
                .put("subtitle", category.subtitle).put("share_id", category.shareId).put("songs", songs))
        }
        val text = JSONObject().put("version", 1).put("accent", _accent.value)
            .put("computer_accent", computerAccent ?: "").put("match_computer", _matchComputer.value)
            .put("categories", list).toString()
        try {
            val temp = File(file.parentFile, "library.json.tmp")
            temp.writeText(text)
            if (!temp.renameTo(file)) {  // write-then-rename, so a crash can't leave half a file
                file.delete()
                temp.renameTo(file)
            }
        } catch (e: IOException) {
            // A full phone, say: the library stays as it is in the app; the next change tries again.
            Log.w("BPB", "Couldn't save the library", e)
        }
    }
}
