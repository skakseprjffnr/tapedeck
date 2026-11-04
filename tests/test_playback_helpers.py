import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import sys, time
sys.path.insert(0, ROOT)
import tapedeck as t

# ── pick_stream: the shapes yt-dlp -J -f bestaudio/best produces
now = time.time()
single = {"format_id": "251", "url": "https://rr1.googlevideo.com/videoplayback?a=1",
          "http_headers": {"User-Agent": "UA/1.0"},
          "formats": [{"format_id": "140", "url": "https://x/140", "acodec": "mp4a"},
                      {"format_id": "251", "url": "https://rr1.googlevideo.com/videoplayback?a=1",
                       "acodec": "opus", "vcodec": "none", "protocol": "https",
                       "available_at": int(now + 5),
                       "http_headers": {"User-Agent": "UA/2.0", "Referer": "https://www.youtube.com/"}}]}
st = t.pick_stream(single)
assert st["format"] == "251" and st["codec"] == "opus"
assert abs(st["available_at"] - int(now + 5)) < 1e-6
assert st["headers"]["User-Agent"] == "UA/2.0", "format headers win over top-level"

merged = {"requested_formats": [{"format_id": "399", "url": "https://v", "acodec": "none", "vcodec": "av01"},
                                {"format_id": "251", "url": "https://a", "acodec": "opus", "vcodec": "none"}]}
assert t.pick_stream(merged)["url"] == "https://a", "audio half of a merged pick"

assert t.pick_stream({"format_id": "18", "url": "https://combined", "acodec": "mp4a", "vcodec": "avc1"})["url"] == "https://combined"
assert t.pick_stream({"format_id": "x", "url": "https://m", "protocol": "http_dash_segments"}) is None
assert t.pick_stream({"format_id": "x", "url": "https://m", "protocol": "sabr"}) is None
assert t.pick_stream({"format_id": "x"}) is None
assert t.pick_stream({"format_id": "x", "url": "https://m", "available_at": now * 1000 + 3000})["available_at"] < 1e11
assert t.pick_stream({"format_id": "x", "url": "https://m", "available_at": "soon"})["available_at"] is None
print("pick_stream: ok")

# ── mpv runs once, in the background, controlled over IPC
args = t.mpv_launch_args("/run/user/1000/tapedeck-mpv-1.sock", 65, True)
for expected in ("--idle=yes", "--input-ipc-server=/run/user/1000/tapedeck-mpv-1.sock", "--no-video",
                 "--ytdl=no", "--volume=65", "--mute=yes", "--volume-max=100", "--keep-open=no",
                 "--gapless-audio=weak", "--prefetch-playlist=yes",
                 "--script-opts-append=autoload-disabled=yes", "--audio-client-name=Tapedeck"):
    assert expected in args, expected
assert "--mute=no" in t.mpv_launch_args("/s", 80, False)
assert t.reply_entry({"error": "success", "data": {"playlist_entry_id": 7}}) == 7
assert t.reply_entry({"error": "success", "data": None}) is None
assert t.reply_entry({"error": "success", "data": {"playlist_entry_id": True}}) is None
print("mpv_launch_args / reply_entry: ok")

# ── finding what yt-dlp saved
import tempfile, pathlib
folder = pathlib.Path(tempfile.mkdtemp())
(folder / "abcdefghijk.webm").write_bytes(b"x" * 10)
(folder / "abcdefghijk.webm.part").write_bytes(b"x" * 99)
(folder / "abcdefghijkl.m4a").write_bytes(b"x" * 99)             # a different id that starts the same
assert t.find_saved_file(folder, "abcdefghijk", "") == folder / "abcdefghijk.webm"
assert t.find_saved_file(folder, "abcdefghijk", str(folder / "abcdefghijk.webm") + "\n") == folder / "abcdefghijk.webm"
assert t.find_saved_file(folder, "zzzzzzzzzzz", "") is None
print("find_saved_file: ok")

# ── page summaries
assert t.format_total(59 * 60) == "59 min" and t.format_total(3600) == "1 h" and t.format_total(4335) == "1 h 12 min"
assert t.size_text(162_000_000) == "162 MB" and t.size_text(1_540_000_000) == "1.5 GB"
print("format_total / size_text: ok")

# ── describe_failure: the real messages people see
cases = {
    "[ffmpeg] https: HTTP error 403 Forbidden\nFailed to open <stream URL>.\nFailed to recognize file format.": "HTTP 403",
    "ERROR: [youtube] abc: Sign in to confirm you’re not a bot. Use --cookies": "not a bot",
    "ERROR: [youtube] abc: Sign in to confirm your age. This video may be inappropriate": "age-restricted",
    "ERROR: [youtube] abc: Video unavailable. This content isn’t available.": "no longer available",
    "ERROR: [youtube] abc: Private video. Sign in if you've been granted access": "private",
    "WARNING: [youtube] No supported JavaScript runtime could be found.\nERROR: [youtube] abc: Requested format is not available": "Deno",
    "ERROR: [youtube] abc: Requested format is not available. Use --list-formats": "playable audio",
    "ERROR: Unable to download API page: HTTP Error 429: Too Many Requests": "limiting",
    "[ao] Could not open/initialize audio device -> no sound.": "audio device",
    "ERROR: [youtube] abc: Unable to download webpage: <urlopen error [Errno -3] Temporary failure in name resolution>": "connection",
}
for text, expected in cases.items():
    got = t.describe_failure(text.splitlines())
    assert expected.lower() in got.lower(), (text, got)
odd = t.describe_failure(["[demux] something", "Error opening input: Invalid data found", "Failed to recognize file format."])
assert odd.startswith("Error opening input: Invalid data found.") and "tapedeck.log" in odd, odd
assert t.describe_failure([]).startswith("Details are in"), t.describe_failure([])
print("describe_failure: ok", len(cases) + 2, "cases")

# ── redact keeps stream URLs (which contain your IP) out of the log
line = "Playing: https://rr3---sn-a5m7lnl6.googlevideo.com/videoplayback?expire=1&ip=1.2.3.4&sig=AB"
assert t.redact(line) == "Playing: <stream URL>"
assert t.redact("ERROR: plain") == "ERROR: plain"
print("redact: ok")
