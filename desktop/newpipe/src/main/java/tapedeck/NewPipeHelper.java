package tapedeck;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.schabi.newpipe.extractor.ListExtractor.InfoItemsPage;
import org.schabi.newpipe.extractor.MediaFormat;
import org.schabi.newpipe.extractor.NewPipe;
import org.schabi.newpipe.extractor.Page;
import org.schabi.newpipe.extractor.ServiceList;
import org.schabi.newpipe.extractor.downloader.Downloader;
import org.schabi.newpipe.extractor.downloader.Request;
import org.schabi.newpipe.extractor.downloader.Response;
import org.schabi.newpipe.extractor.exceptions.ReCaptchaException;
import org.schabi.newpipe.extractor.playlist.PlaylistInfo;
import org.schabi.newpipe.extractor.stream.AudioStream;
import org.schabi.newpipe.extractor.stream.DeliveryMethod;
import org.schabi.newpipe.extractor.stream.Stream;
import org.schabi.newpipe.extractor.stream.StreamInfo;
import org.schabi.newpipe.extractor.stream.StreamInfoItem;
import org.schabi.newpipe.extractor.stream.VideoStream;

/**
 * Tapedeck's NewPipe helper: one command in, one line of JSON out, in yt-dlp's shapes where
 * yt-dlp has one, so Tapedeck reads both the same way.
 *
 *   info ID                                   title, channel, duration
 *   stream ID [--format auto|opus|aac] [--quality best|medium|small]
 *                                             the chosen audio stream's address
 *   video ID [--height 720] [--format mp4|best] [--single]
 *                                             a video stream and its sound, or one file with both
 *   playlist URL [--limit 5000]               the playlist's songs
 *   serve                                     stay running: each line in is "ID<tab>command<tab>args",
 *                                             each line out "ID<tab>answer" (Java starts only once)
 *
 * Failures print {"error": "...", "kind": "age" | "bot" | "unavailable" | "other"}, exit 1.
 * Output is plain ASCII (other characters escaped), so no console can garble it.
 */
public final class NewPipeHelper {
    private static final String BROWSER =
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0";
    private static final Set<String> OPUS = Set.of("249", "250", "251", "774");
    private static final Set<String> AAC = Set.of("139", "140", "141");
    private static final Pattern ITAG = Pattern.compile("[?&]itag=(\\d+)");
    private static final Pattern CLIENT = Pattern.compile("[?&]c=([A-Z_]+)");
    private static final Pattern DIGITS = Pattern.compile("(\\d+)");
    private static final Pattern VIDEO_ID = Pattern.compile("(?:[?&]v=|youtu\\.be/|/shorts/)([A-Za-z0-9_-]{11})");

    private NewPipeHelper() {
    }

    public static void main(String[] args) {
        try {
            if (args.length < 1) {
                throw new IllegalArgumentException("usage: info|stream|video|playlist|serve ...");
            }
            NewPipe.init(new Fetcher());
            if (args[0].equals("serve")) {
                serve();
                return;
            }
            System.out.println(handle(args));
            System.out.flush();
            System.exit(0);
        } catch (Throwable error) {
            System.out.println(failure(error));
            System.out.flush();
            System.exit(1);
        }
    }

    /** Answers requests until Tapedeck closes the input, four at a time. */
    private static void serve() throws IOException, InterruptedException {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        BufferedReader input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        emit("0", obj("ready", "true"));
        String line;
        while ((line = input.readLine()) != null) {
            String[] parts = line.split("\t");
            if (parts.length < 2) {
                continue;
            }
            String id = parts[0];
            String[] request = Arrays.copyOfRange(parts, 1, parts.length);
            pool.submit(() -> {
                String answer;
                try {
                    answer = handle(request);
                } catch (Throwable error) {
                    answer = failure(error);
                }
                emit(id, answer);
            });
        }
        pool.shutdown();
        pool.awaitTermination(30, TimeUnit.SECONDS);
        System.exit(0);
    }

    private static synchronized void emit(String id, String answer) {
        System.out.println(id + "\t" + answer);
        System.out.flush();
    }

    private static String failure(Throwable error) {
        return obj("error", q(message(error)), "kind", q(kind(error)));
    }

    private static String handle(String[] args) throws Exception {
        String answer;
        switch (args[0]) {
            case "version":
                answer = obj("newpipe", q("v0.26.5"));
                break;
            case "info":
                answer = info(StreamInfo.getInfo(watch(need(args, 1))));
                break;
            case "stream":
                answer = stream(need(args, 1), option(args, "--format", "auto"), option(args, "--quality", "best"));
                break;
            case "video":
                answer = video(need(args, 1), number(option(args, "--height", "720"), 720),
                    option(args, "--format", "mp4"), flag(args, "--single"));
                break;
            case "playlist":
                answer = playlist(need(args, 1), number(option(args, "--limit", "5000"), 5000));
                break;
            default:
                throw new IllegalArgumentException("unknown command: " + args[0]);
        }
        return answer;
    }

    // ── Commands ────────────────────────────────────────────────────────────

    private static String info(StreamInfo info) {
        return obj("id", q(info.getId()), "title", q(info.getName()), "channel", q(info.getUploaderName()),
            "uploader", q(info.getUploaderName()), "duration", Long.toString(Math.max(0, info.getDuration())));
    }

    private static String stream(String id, String format, String quality) throws Exception {
        StreamInfo info = StreamInfo.getInfo(watch(id));
        AudioStream best = pickAudio(usableAudio(info), format, quality);
        if (best == null) {
            throw new IOException("YouTube didn't offer audio for this song");
        }
        String url = best.getContent();
        String itag = itag(url);
        String ext = OPUS.contains(itag) ? "webm" : AAC.contains(itag) ? "m4a" : suffix(best, "webm");
        String codec = OPUS.contains(itag) ? "opus" : AAC.contains(itag) ? "mp4a" : "unknown";
        return obj("id", q(info.getId()), "title", q(info.getName()), "channel", q(info.getUploaderName()),
            "uploader", q(info.getUploaderName()), "duration", Long.toString(Math.max(0, info.getDuration())),
            "url", q(url), "format_id", q(itag), "ext", q(ext), "acodec", q(codec),
            "abr", Integer.toString(kbps(best)), "http_headers", headers(url));
    }

    private static String video(String id, int height, String format, boolean single) throws Exception {
        StreamInfo info = StreamInfo.getInfo(watch(id));
        boolean mp4 = !"best".equals(format);
        if (!single) {  // above 360p, YouTube sends the picture and the sound separately
            VideoStream picture = pickVideo(info.getVideoOnlyStreams(), height, mp4);
            AudioStream sound = pickAudio(usableAudio(info), mp4 ? "aac" : "auto", "best");
            if (picture != null && sound != null) {
                return obj("title", q(info.getName()), "video", streamJson(picture, "mp4"),
                    "audio", streamJson(sound, mp4 ? "m4a" : "webm"));
            }
        }
        VideoStream both = pickVideo(info.getVideoStreams(), height, mp4);
        if (both == null) {
            throw new IOException("YouTube didn't offer this video at " + height + "p or less");
        }
        return obj("title", q(info.getName()), "single", streamJson(both, "mp4"));
    }

    private static String playlist(String url, int limit) throws Exception {
        PlaylistInfo info = PlaylistInfo.getInfo(url);
        List<StreamInfoItem> items = new ArrayList<>(info.getRelatedItems());
        Page page = info.getNextPage();
        boolean more = info.hasNextPage();
        while (more && items.size() < limit) {
            InfoItemsPage<StreamInfoItem> next = PlaylistInfo.getMoreItems(ServiceList.YouTube, url, page);
            items.addAll(next.getItems());
            page = next.getNextPage();
            more = next.hasNextPage();
        }
        StringBuilder entries = new StringBuilder("[");
        int count = 0;
        for (StreamInfoItem item : items) {
            String videoId = videoId(item.getUrl());
            if (videoId.isEmpty() || count >= limit) {
                continue;
            }
            if (count++ > 0) {
                entries.append(',');
            }
            entries.append(obj("id", q(videoId), "url", q(item.getUrl()), "title", q(item.getName()),
                "channel", q(item.getUploaderName()),
                "duration", item.getDuration() > 0 ? Long.toString(item.getDuration()) : "null"));
        }
        entries.append(']');
        return obj("id", q(info.getId()), "title", q(info.getName()), "channel", q(info.getUploaderName()),
            "uploader", q(info.getUploaderName()), "entries", entries.toString());
    }

    // ── Choosing streams ────────────────────────────────────────────────────

    private static List<AudioStream> usableAudio(StreamInfo info) {
        List<AudioStream> streams = new ArrayList<>();
        for (AudioStream stream : info.getAudioStreams()) {
            if (stream.isUrl() && stream.getDeliveryMethod() == DeliveryMethod.PROGRESSIVE_HTTP) {
                streams.add(stream);
            }
        }
        return streams;
    }

    /** The chosen codec (when the song has it), at the best quality at or under the target. */
    private static AudioStream pickAudio(List<AudioStream> streams, String format, String quality) {
        Set<String> wanted = "opus".equals(format) ? OPUS : "aac".equals(format) ? AAC : null;
        List<AudioStream> pool = new ArrayList<>();
        for (AudioStream stream : streams) {
            if (wanted == null || wanted.contains(itag(stream.getContent()))) {
                pool.add(stream);
            }
        }
        if (pool.isEmpty()) {
            pool = streams;
        }
        int target = "medium".equals(quality) ? 128 : "small".equals(quality) ? 64 : -1;
        AudioStream best = null;
        for (AudioStream stream : pool) {
            int rate = kbps(stream);
            boolean fits = target < 0 || (rate >= 1 && rate <= target + 8);
            if (fits && (best == null || rate > kbps(best))) {
                best = stream;
            }
        }
        if (best == null) {  // nothing that small: the smallest there is
            for (AudioStream stream : pool) {
                if (best == null || kbps(stream) < kbps(best)) {
                    best = stream;
                }
            }
        }
        return best;
    }

    /** The tallest stream at or under the height, MP4 first when asked for. */
    private static VideoStream pickVideo(List<VideoStream> streams, int height, boolean mp4) {
        VideoStream best = null;
        for (int pass = 0; pass < 2 && best == null; pass++) {
            int bestHeight = -1;
            for (VideoStream stream : streams) {
                if (!stream.isUrl() || stream.getDeliveryMethod() != DeliveryMethod.PROGRESSIVE_HTTP) {
                    continue;
                }
                int tall = heightOf(stream);
                if (tall <= 0 || tall > height) {
                    continue;
                }
                if (pass == 0 && mp4 && !"mp4".equals(suffix(stream, ""))) {
                    continue;
                }
                if (tall > bestHeight) {
                    best = stream;
                    bestHeight = tall;
                }
            }
        }
        return best;
    }

    private static int kbps(AudioStream stream) {
        int raw = stream.getAverageBitrate();
        return raw > 10_000 ? raw / 1000 : raw;  // some streams report bits per second
    }

    private static int heightOf(VideoStream stream) {
        Matcher matcher = DIGITS.matcher(String.valueOf(stream.getResolution()));
        return matcher.find() ? Integer.parseInt(matcher.group(1)) : -1;
    }

    private static String suffix(Stream stream, String fallback) {
        MediaFormat format = stream.getFormat();
        return format == null || format.getSuffix() == null ? fallback : format.getSuffix();
    }

    private static String streamJson(Stream stream, String fallbackExt) {
        String url = stream.getContent();
        return obj("url", q(url), "ext", q(suffix(stream, fallbackExt)), "format_id", q(itag(url)),
            "http_headers", headers(url));
    }

    /** Streams meant for YouTube's website expect the website's headers. */
    private static String headers(String url) {
        Matcher matcher = CLIENT.matcher(url);
        String client = matcher.find() ? matcher.group(1) : "";
        if (client.startsWith("WEB") || client.startsWith("MWEB") || client.startsWith("TVHTML5")) {
            return obj("User-Agent", q(BROWSER), "Origin", q("https://www.youtube.com"),
                "Referer", q("https://www.youtube.com/"));
        }
        return "{}";
    }

    private static String itag(String url) {
        Matcher matcher = ITAG.matcher(url == null ? "" : url);
        return matcher.find() ? matcher.group(1) : "";
    }

    private static String videoId(String url) {
        Matcher matcher = VIDEO_ID.matcher(url == null ? "" : url);
        return matcher.find() ? matcher.group(1) : "";
    }

    private static String watch(String id) {
        return "https://www.youtube.com/watch?v=" + id;
    }

    // ── Errors ──────────────────────────────────────────────────────────────

    private static String kind(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            String name = cause.getClass().getSimpleName();
            if (name.equals("AgeRestrictedContentException")) {
                return "age";
            }
            if (name.equals("ReCaptchaException") || name.equals("SignInConfirmNotBotException")) {
                return "bot";
            }
            if (name.contains("NotAvailable") || name.contains("Private") || name.contains("Geographic")
                || name.contains("Paid") || name.contains("Terminated") || name.contains("Unsupported")) {
                return "unavailable";
            }
        }
        return "other";
    }

    private static String message(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            if (cause.getMessage() != null && !cause.getMessage().isBlank()) {
                return cause.getMessage();
            }
        }
        return error.getClass().getSimpleName();
    }

    // ── Arguments and JSON ──────────────────────────────────────────────────

    private static String need(String[] args, int index) {
        if (args.length <= index || args[index].isBlank()) {
            throw new IllegalArgumentException("missing argument for " + args[0]);
        }
        return args[index];
    }

    private static String option(String[] args, String name, String fallback) {
        for (int i = 1; i + 1 < args.length; i++) {
            if (args[i].equals(name)) {
                return args[i + 1];
            }
        }
        return fallback;
    }

    private static boolean flag(String[] args, String name) {
        for (String arg : args) {
            if (arg.equals(name)) {
                return true;
            }
        }
        return false;
    }

    private static int number(String text, int fallback) {
        try {
            return Integer.parseInt(text.trim());
        } catch (NumberFormatException e) {
            return fallback;
        }
    }

    /** A JSON object from key/value pairs; the values are already JSON. */
    private static String obj(String... pairs) {
        StringBuilder out = new StringBuilder("{");
        for (int i = 0; i + 1 < pairs.length; i += 2) {
            if (i > 0) {
                out.append(',');
            }
            out.append(q(pairs[i])).append(':').append(pairs[i + 1]);
        }
        return out.append('}').toString();
    }

    /** A JSON string, in plain ASCII. */
    private static String q(String text) {
        if (text == null) {
            return "null";
        }
        StringBuilder out = new StringBuilder("\"");
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '"') {
                out.append("\\\"");
            } else if (c == '\\') {
                out.append("\\\\");
            } else if (c == '\n') {
                out.append("\\n");
            } else if (c < 0x20 || c > 0x7e) {
                out.append(String.format("\\u%04x", (int) c));
            } else {
                out.append(c);
            }
        }
        return out.append('"').toString();
    }

    // ── Fetching pages for NewPipe ──────────────────────────────────────────

    private static final class Fetcher extends Downloader {
        // Java's HTTP client sets these itself (and doesn't unpack compressed answers).
        private static final Set<String> SKIPPED =
            Set.of("connection", "content-length", "expect", "host", "upgrade", "accept-encoding");
        private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(15))
            .build();

        @Override
        public Response execute(Request request) throws IOException, ReCaptchaException {
            HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(request.url()))
                .timeout(Duration.ofSeconds(30));
            boolean agent = false;
            for (Map.Entry<String, List<String>> header : request.headers().entrySet()) {
                String name = header.getKey();
                if (name == null || SKIPPED.contains(name.toLowerCase(Locale.ROOT))) {
                    continue;
                }
                if (name.equalsIgnoreCase("User-Agent")) {
                    agent = true;
                }
                for (String value : header.getValue()) {
                    builder.header(name, value);
                }
            }
            if (!agent) {
                builder.header("User-Agent", BROWSER);
            }
            byte[] data = request.dataToSend();
            builder.method(request.httpMethod(), data == null
                ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofByteArray(data));
            try {
                HttpResponse<String> response = client.send(builder.build(), HttpResponse.BodyHandlers.ofString());
                if (response.statusCode() == 429) {
                    throw new ReCaptchaException("YouTube is asking this computer to slow down", request.url());
                }
                return new Response(response.statusCode(), "", response.headers().map(), response.body(),
                    response.uri().toString());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException("Interrupted", e);
            }
        }
    }
}
