package app.tapedeck.player

import android.net.Uri
import java.io.IOException
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import org.schabi.newpipe.extractor.NewPipe
import org.schabi.newpipe.extractor.downloader.Downloader
import org.schabi.newpipe.extractor.downloader.Request
import org.schabi.newpipe.extractor.downloader.Response
import org.schabi.newpipe.extractor.exceptions.ReCaptchaException
import org.schabi.newpipe.extractor.stream.AudioStream
import org.schabi.newpipe.extractor.stream.DeliveryMethod
import org.schabi.newpipe.extractor.ServiceList
import org.schabi.newpipe.extractor.playlist.PlaylistInfo
import org.schabi.newpipe.extractor.stream.StreamInfo
import org.schabi.newpipe.extractor.stream.StreamInfoItem
import org.schabi.newpipe.extractor.stream.VideoStream

/** YouTube through NewPipeExtractor, which solves YouTube's JavaScript checks in-app. */
object YouTube {
    private const val BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0"
    private const val STREAM_LIFETIME_MS = 45 * 60 * 1000L  // YouTube's stream links expire after a few hours

    val http: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    private class Found(val url: String, val at: Long)

    private val found = ConcurrentHashMap<String, Found>()
    private val foundVideos = ConcurrentHashMap<String, Found>()

    /** Audio for songs saved from YouTube: "auto", "opus" or "aac", and "best", "medium" or "small". */
    @Volatile
    var preferredFormat = "auto"

    @Volatile
    var preferredQuality = "best"

    // YouTube's own numbers for its audio streams (yt-dlp calls them format ids).
    val OPUS_ITAGS = setOf("249", "250", "251", "774")
    val AAC_ITAGS = setOf("139", "140", "141")

    fun forgetAll() {
        found.clear()
        foundVideos.clear()
    }

    private fun kbps(stream: AudioStream): Int {
        val raw = stream.averageBitrate
        return if (raw > 10_000) raw / 1000 else raw  // some streams report bits per second
    }

    /** The stream for the chosen format (when the song has it) and quality. */
    private fun pick(streams: List<AudioStream>): AudioStream? {
        val itags = when (preferredFormat) {
            "opus" -> OPUS_ITAGS
            "aac" -> AAC_ITAGS
            else -> null
        }
        val pool = if (itags == null) streams else streams.filter { itagOf(it.content) in itags }.ifEmpty { streams }
        val target = when (preferredQuality) {
            "medium" -> 128
            "small" -> 64
            else -> return pool.maxByOrNull { kbps(it) }
        }
        // The best at or under the target (a little leeway: YouTube's figures are averages),
        // or the smallest there is.
        return pool.filter { kbps(it) in 1..(target + 8) }.maxByOrNull { kbps(it) }
            ?: pool.minByOrNull { kbps(it) }
    }
    private var started = false

    @Synchronized
    private fun start() {
        if (!started) {
            NewPipe.init(Fetcher)
            started = true
        }
    }

    /** YouTube plays this only for a signed-in, age-verified account; the phone can't sign in. */
    class AgeRestricted : IOException(
        "Age-restricted: YouTube plays it only for a signed-in account. It can come from your " +
            "computer, signed in there.",
    )

    private val AGE_WORDS = Regex("age[- ]restrict|confirm your age|inappropriate for some users",
        RegexOption.IGNORE_CASE)

    /** Whether an error (or what caused it) is YouTube's age restriction. */
    fun isAgeRestricted(error: Throwable?): Boolean =
        generateSequence(error) { it.cause }.take(8).any { cause ->
            cause is AgeRestricted || cause.javaClass.simpleName == "AgeRestrictedContentException" ||
                cause.message?.let { AGE_WORDS.containsMatchIn(it) } == true
        }

    /** YouTube no longer offers the format a partly saved copy began in, so it can't be finished. */
    class FormatGone(message: String) : IOException(message)

    fun itagOf(url: String): String? = Uri.parse(url).getQueryParameter("itag")

    /**
     * The best audio-only stream for a song, on a background thread (the player's loader).
     * With [itag], exactly that format, so a partly saved copy is finished with the same bytes.
     */
    fun audioUrl(videoId: String, itag: String? = null): String {
        found[videoId]?.let {
            val fresh = System.currentTimeMillis() - it.at < STREAM_LIFETIME_MS
            if (fresh && (itag == null || itagOf(it.url) == itag)) return it.url
        }
        val url = secondTry({ newPipeAudio(videoId, itag) }) {
            YtDlp.audioUrl(videoId, itag, preferredFormat, preferredQuality)
        }
        found[videoId] = Found(url, System.currentTimeMillis())
        return url
    }

    /**
     * NewPipe first (quick), then yt-dlp (slower, and the most up to date). When both fail, the
     * more telling reason wins: age-restricted, then a format that's gone, then yt-dlp's.
     */
    private fun secondTry(first: () -> String, second: () -> String): String {
        val problem = try {
            return first()
        } catch (e: Exception) {
            e
        }
        try {
            return second()
        } catch (again: Exception) {
            if (problem is AgeRestricted || again is AgeRestricted) throw AgeRestricted()
            if (problem is FormatGone && again is FormatGone) throw again
            throw (again as? IOException) ?: IOException(again.message ?: problem.message, again)
        }
    }

    private fun newPipeAudio(videoId: String, itag: String?): String {
        val info = streamInfo(videoId)
        val streams = info.audioStreams.filter { it.deliveryMethod == DeliveryMethod.PROGRESSIVE_HTTP && it.isUrl }
        val chosen = if (itag != null) {
            streams.firstOrNull { itagOf(it.content) == itag } ?: throw FormatGone("That format of the song is gone")
        } else {
            pick(streams) ?: throw IOException("YouTube didn't offer audio for this song")
        }
        return chosen.content
    }

    private fun streamInfo(videoId: String): StreamInfo {
        start()
        return try {
            StreamInfo.getInfo("https://www.youtube.com/watch?v=$videoId")
        } catch (e: Exception) {
            if (isAgeRestricted(e)) throw AgeRestricted()
            if (e is IOException) throw e
            throw IOException(e.message ?: "YouTube wouldn't play this song", e)
        }
    }

    // H.264 in MP4: every phone decodes it in hardware, which spares the battery.
    val AVC_ITAGS = setOf("160", "133", "134", "135", "136", "137", "298", "299")

    private fun heightOf(stream: VideoStream): Int =
        Regex("(\\d+)").find(stream.resolution.orEmpty())?.groupValues?.get(1)?.toIntOrNull() ?: 0

    /** The tallest video at or under the height (H.264 first), or else the smallest there is. */
    private fun pickVideo(streams: List<VideoStream>, maxHeight: Int): VideoStream? {
        val fits = streams.filter { heightOf(it) in 1..maxHeight }
        return fits.filter { itagOf(it.content) in AVC_ITAGS }.ifEmpty { fits }.maxByOrNull { heightOf(it) }
            ?: streams.filter { heightOf(it) > 0 }.minByOrNull { heightOf(it) }
    }

    /**
     * A song's video, without sound (the song's own audio plays alongside it), on a background
     * thread. With [itag], exactly that format, so a partly saved copy is finished with the same bytes.
     */
    fun videoUrl(videoId: String, itag: String? = null, maxHeight: Int = 720): String {
        foundVideos[videoId]?.let {
            val fresh = System.currentTimeMillis() - it.at < STREAM_LIFETIME_MS
            if (fresh && (itag == null || itagOf(it.url) == itag)) return it.url
        }
        val url = secondTry({ newPipeVideo(videoId, itag, maxHeight) }) { YtDlp.videoUrl(videoId, itag, maxHeight) }
        foundVideos[videoId] = Found(url, System.currentTimeMillis())
        return url
    }

    private fun newPipeVideo(videoId: String, itag: String?, maxHeight: Int): String {
        val info = streamInfo(videoId)
        val streams = info.videoOnlyStreams.filter { it.deliveryMethod == DeliveryMethod.PROGRESSIVE_HTTP && it.isUrl }
        val chosen = if (itag != null) {
            streams.firstOrNull { itagOf(it.content) == itag } ?: throw FormatGone("That format of the video is gone")
        } else {
            pickVideo(streams, maxHeight) ?: throw IOException("YouTube didn't offer this video")
        }
        return chosen.content
    }

    class Lookup(val title: String, val channel: String, val seconds: Int)

    /** A song's title, channel and length, for songs added on this phone. Background thread. */
    fun lookup(videoId: String): Lookup? = try {
        val info = streamInfo(videoId)
        Lookup(info.name.orEmpty(), info.uploaderName.orEmpty(), info.duration.toInt())
    } catch (e: Exception) {
        try {
            YtDlp.lookup(videoId)
        } catch (again: Exception) {
            null
        }
    }

    /** A playlist's name and songs (up to [limit]), for adding them. Background thread. */
    fun playlist(url: String, limit: Int = 1000): Pair<String, List<Song>> {
        start()
        val info = try {
            PlaylistInfo.getInfo(url)
        } catch (e: Exception) {
            throw IOException(e.message ?: "YouTube wouldn't show that playlist", e)
        }
        val items = ArrayList<StreamInfoItem>(info.relatedItems)
        var page = info.nextPage
        var more = info.hasNextPage()
        while (more && items.size < limit) {
            val next = PlaylistInfo.getMoreItems(ServiceList.YouTube, url, page)
            items.addAll(next.items)
            page = next.nextPage
            more = next.hasNextPage()
        }
        val songs = items.mapNotNull { item ->
            Links.videoId(item.url)?.let { id -> Song(id, item.name.orEmpty(), item.uploaderName.orEmpty(), item.duration.toInt().coerceAtLeast(0)) }
        }.distinctBy { it.videoId }.take(limit)
        return info.name.orEmpty() to songs
    }

    /** A JSON request to your computer (syncing), answered with JSON. */
    fun postJson(url: String, body: JSONObject): JSONObject {
        val request = okhttp3.Request.Builder().url(url)
            .post(body.toString().toRequestBody("application/json".toMediaType()))
            .build()
        http.newCall(request).execute().use { response ->
            if (response.code == 404) throw NotThere()
            if (!response.isSuccessful) throw IOException("HTTP ${response.code}")
            return JSONObject(response.body?.string().orEmpty())
        }
    }

    /** The computer doesn't sync (an older BPB): it can only send its library. */
    class NotThere : IOException("Not there")

    /** After a playback error, look the song up fresh next time. */
    fun forget(videoId: String) {
        found.remove(videoId)
        foundVideos.remove(videoId)
    }

    /** Streams meant for YouTube's website expect the website's headers. */
    fun streamHeaders(url: String): Map<String, String> {
        val client = Uri.parse(url).getQueryParameter("c").orEmpty()
        return if (client.startsWith("WEB") || client.startsWith("MWEB") || client.startsWith("TVHTML5")) {
            mapOf("User-Agent" to BROWSER, "Origin" to "https://www.youtube.com", "Referer" to "https://www.youtube.com/")
        } else {
            emptyMap()
        }
    }

    /** Title and channel through YouTube's oEmbed: quick, and needs no extraction. */
    fun details(videoId: String): Pair<String, String>? = try {
        val url = "https://www.youtube.com/oembed".toHttpUrl().newBuilder()
            .addQueryParameter("format", "json")
            .addQueryParameter("url", "https://www.youtube.com/watch?v=$videoId")
            .build()
        http.newCall(okhttp3.Request.Builder().url(url).build()).execute().use { response ->
            if (!response.isSuccessful) {
                null
            } else {
                val json = JSONObject(response.body?.string().orEmpty())
                json.optString("title", "").takeIf { it.isNotEmpty() }?.let { it to json.optString("author_name", "") }
            }
        }
    } catch (e: Exception) {
        null
    }

    fun fetchText(url: String): String {
        http.newCall(okhttp3.Request.Builder().url(url).build()).execute().use { response ->
            if (!response.isSuccessful) throw IOException("HTTP ${response.code}")
            return response.body?.string().orEmpty()
        }
    }

    private object Fetcher : Downloader() {
        override fun execute(request: Request): Response {
            val builder = okhttp3.Request.Builder().url(request.url())
            var hasAgent = false
            for ((name, values) in request.headers()) {
                if (name.equals("User-Agent", ignoreCase = true)) hasAgent = true
                builder.removeHeader(name)
                for (value in values) builder.addHeader(name, value)
            }
            if (!hasAgent) builder.header("User-Agent", BROWSER)
            builder.method(request.httpMethod(), request.dataToSend()?.toRequestBody())
            http.newCall(builder.build()).execute().use { response ->
                if (response.code == 429) {
                    throw ReCaptchaException("YouTube is asking this phone to slow down", request.url())
                }
                return Response(response.code, response.message, response.headers.toMultimap(),
                    response.body?.string(), response.request.url.toString())
            }
        }
    }
}

/** Import from a scanned QR code (a one-time link to the computer) or a pasted code. */
object Importer {
    fun run(store: LibraryStore, input: String): String {
        val text = input.trim()
        val isLink = text.startsWith("http://", ignoreCase = true) || text.startsWith("https://", ignoreCase = true)
        if (isLink && "/t/" in text) synced(store, text)?.let { return it }  // else an older BPB there
        val code = if (!isLink) text else try {
            YouTube.fetchText(text)
        } catch (e: IOException) {
            throw IllegalStateException("Couldn't reach your computer. Check that your phone is on the same " +
                "Wi-Fi and that Sync with your phone is still open there, then scan again.")
        }
        // Before importing (which starts saving), find out which songs the computer can send,
        // so those never start downloading from YouTube.
        var fromComputer = 0
        if (isLink) {
            Codes.read(code)?.let { parsed ->
                val songIds = parsed.categories.flatMap { category -> category.songs.map { it.videoId } }
                fromComputer = try {
                    Offline.offerComputer(text, songIds)
                } catch (e: IOException) {
                    0  // the songs come from YouTube instead
                }
            }
        }
        val result = store.importCode(code)
        BPB.fillInDetails(store)
        Offline.syncSoon(store)
        if (fromComputer > 0) Offline.switchToComputer()  // songs partway through from YouTube
        val parts = ArrayList<String>()
        if (result.added > 0) parts.add("added ${result.added} ${if (result.added == 1) "category" else "categories"}")
        if (result.updated > 0) parts.add("updated ${result.updated}")
        val copying = if (fromComputer > 0) " Copying ${songCount(fromComputer)} from your computer." else ""
        return "Imported: ${parts.joinToString(" and ")}.$copying"
    }

    /**
     * Syncs both ways with BPB on the computer, which merges (see its sync_libraries) and answers
     * with the library both now have. Null when the computer has an older BPB, which only sends.
     */
    private fun synced(store: LibraryStore, link: String): String? {
        val answer = try {
            YouTube.postJson(link.replace("/t/", "/y/"), store.syncRequest())
        } catch (e: YouTube.NotThere) {
            return null
        } catch (e: Exception) {
            throw IllegalStateException("Couldn't reach your computer. Check that your phone is on the same " +
                "Wi-Fi and that Sync with your phone is still open there, then scan again.")
        }
        val code = answer.optString("code", "")
        val parsed = Codes.read(code) ?: throw IllegalStateException("Your computer's answer was damaged. Sync again.")
        val before = store.categories.value.flatMapTo(HashSet()) { category -> category.songs.map { it.videoId } }
        // Before taking it in (which starts saving), find out which songs the computer can send,
        // so those never start downloading from YouTube.
        val songIds = parsed.categories.flatMap { category -> category.songs.map { it.videoId } }
        val fromComputer = try {
            Offline.offerComputer(link, songIds)
        } catch (e: IOException) {
            0  // the songs come from YouTube instead
        }
        store.applySync(code)
        BPB.fillInDetails(store)
        Offline.syncSoon(store)
        if (fromComputer > 0) Offline.switchToComputer()
        val came = songIds.toSet().count { it !in before }
        val parts = ArrayList<String>()
        if (came > 0) parts.add("${songCount(came)} came from your computer")
        answer.optInt("added_here", 0).takeIf { it > 0 }?.let { parts.add("${songCount(it)} went to it") }
        answer.optInt("removed_here", 0).takeIf { it > 0 }?.let { parts.add("${songCount(it)} removed there too") }
        answer.optInt("deleted_here", 0).takeIf { it > 0 }?.let {
            parts.add("$it ${if (it == 1) "category" else "categories"} deleted there too")
        }
        val copying = if (fromComputer > 0) " Copying ${songCount(fromComputer)} from your computer." else ""
        return (if (parts.isEmpty()) "Synced: both had the same." else "Synced: ${parts.joinToString("; ")}.") + copying
    }
}
