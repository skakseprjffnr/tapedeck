package app.tapedeck.player

import android.content.Context
import android.util.Log
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import com.yausername.youtubedl_android.mapper.VideoFormat
import com.yausername.youtubedl_android.mapper.VideoInfo
import java.io.IOException
import java.util.concurrent.Semaphore

/**
 * yt-dlp, through youtubedl-android: Python and yt-dlp inside the app, with QuickJS for
 * YouTube's JavaScript challenges. It's slower to start than NewPipe, so it's the second try,
 * for whatever NewPipe can't get. It updates itself (at most once a day), so it keeps working
 * when YouTube changes something, without waiting for a new BPB.
 */
object YtDlp {
    private const val UPDATE_EVERY_MS = 24 * 60 * 60 * 1000L
    private val turns = Semaphore(2)  // each run is a Python process: two at a time at most

    @Volatile
    private var app: Context? = null

    @Volatile
    private var ready: Boolean? = null  // null: not started yet

    fun setUp(context: Context) {
        app = context.applicationContext
        updateIfDue()
    }

    @Synchronized
    private fun start(): Boolean {
        ready?.let { return it }
        val context = app ?: return false
        val started = try {
            YoutubeDL.getInstance().init(context)
            true
        } catch (e: Exception) {
            Log.w("BPB", "yt-dlp couldn't start", e)
            false
        }
        ready = started
        return started
    }

    private fun updateIfDue() {
        val context = app ?: return
        val preferences = context.getSharedPreferences("ytdlp", Context.MODE_PRIVATE)
        if (System.currentTimeMillis() - preferences.getLong("updated", 0L) < UPDATE_EVERY_MS) return
        Thread {
            if (!start()) return@Thread
            try {
                YoutubeDL.getInstance().updateYoutubeDL(context, YoutubeDL.UpdateChannel.STABLE)
                preferences.edit().putLong("updated", System.currentTimeMillis()).apply()
            } catch (e: Exception) {
                Log.w("BPB", "yt-dlp didn't update", e)
            }
        }.apply { isDaemon = true }.start()
    }

    /** What yt-dlp knows about a video, on a background thread. */
    fun info(videoId: String): VideoInfo {
        if (!start()) throw IOException("yt-dlp isn't available on this phone")
        turns.acquire()
        try {
            val request = YoutubeDLRequest("https://www.youtube.com/watch?v=$videoId")
            request.addOption("--no-playlist")
            request.addOption("--socket-timeout", "15")
            return YoutubeDL.getInstance().getInfo(request)
        } catch (e: Exception) {
            if (YouTube.isAgeRestricted(e)) throw YouTube.AgeRestricted()
            if (e is IOException) throw e
            throw IOException(e.message ?: "yt-dlp couldn't get it", e)
        } finally {
            turns.release()
        }
    }

    // YouTube's format number, without yt-dlp's suffixes ("251-drc" is 251 with louder audio).
    private fun itagOf(format: VideoFormat): String = format.formatId.orEmpty().substringBefore("-")

    private fun direct(format: VideoFormat): Boolean {
        val url = format.url.orEmpty()
        return url.startsWith("https://") && ".m3u8" !in url && "/manifest/" !in url
    }

    private fun number(value: Any?): Double = (value as? Number)?.toDouble() ?: 0.0

    /** An audio-only stream, picked the way the NewPipe one is. With [itag], exactly that one. */
    fun audioUrl(videoId: String, itag: String?, format: String, quality: String): String {
        val streams = info(videoId).formats.orEmpty().filter {
            direct(it) && it.vcodec == "none" && it.acodec.orEmpty().let { codec -> codec.isNotEmpty() && codec != "none" }
        }
        if (itag != null) {
            return streams.firstOrNull { itagOf(it) == itag }?.url
                ?: throw YouTube.FormatGone("That format of the song is gone")
        }
        val wanted = when (format) {
            "opus" -> YouTube.OPUS_ITAGS
            "aac" -> YouTube.AAC_ITAGS
            else -> null
        }
        val pool = if (wanted == null) streams else streams.filter { itagOf(it) in wanted }.ifEmpty { streams }
        val target = when (quality) {
            "medium" -> 128.0
            "small" -> 64.0
            else -> Double.MAX_VALUE
        }
        val chosen = pool.filter { number(it.abr) in 1.0..(target + 8.0) }.maxByOrNull { number(it.abr) }
            ?: pool.minByOrNull { number(it.abr) }
        return chosen?.url ?: throw IOException("YouTube didn't offer audio for this song")
    }

    /** A video stream without sound, picked the way the NewPipe one is. */
    fun videoUrl(videoId: String, itag: String?, maxHeight: Int): String {
        val streams = info(videoId).formats.orEmpty().filter {
            direct(it) && it.acodec == "none" && it.vcodec.orEmpty().let { codec -> codec.isNotEmpty() && codec != "none" }
        }
        if (itag != null) {
            return streams.firstOrNull { itagOf(it) == itag }?.url
                ?: throw YouTube.FormatGone("That format of the video is gone")
        }
        val fits = streams.filter { number(it.height).toInt() in 1..maxHeight }
        val chosen = fits.filter { itagOf(it) in YouTube.AVC_ITAGS }.ifEmpty { fits }.maxByOrNull { number(it.height) }
            ?: streams.filter { number(it.height) > 0 }.minByOrNull { number(it.height) }
        return chosen?.url ?: throw IOException("YouTube didn't offer this video")
    }

    /** Title, channel and length, when NewPipe couldn't say. */
    fun lookup(videoId: String): YouTube.Lookup {
        val info = info(videoId)
        return YouTube.Lookup(info.title.orEmpty(), info.uploader.orEmpty(), number(info.duration).toInt())
    }
}
