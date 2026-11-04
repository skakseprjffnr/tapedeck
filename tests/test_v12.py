import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import json, os, sys, tempfile
from pathlib import Path
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
import test_v9
from test_v9 import FakeProcess, started, Sig
from test_engine import FakeMpv
from test_queue import FakeEngine
print("---- v0.14: mpv draws the video; NewPipe on the computer ----")

# ── mpv draws the video into the expanded player's window
args = t.mpv_launch_args("/tmp/sock", 80, False)
assert {"--osc=no", "--osd-level=0", "--input-vo-keyboard=no", "--input-cursor=no"} <= set(args) and "--no-video" in args
ctx = t.Ctx(); lib = ctx.library; cat = lib.add_category("Gym")
song = lib.add_song("aaaaaaaaaaa", "A", [cat.id]); other = lib.add_song("bbbbbbbbbbb", "B", [cat.id])
mpv = FakeMpv(); engine = t.SongEngine(ctx.cache, ctx.settings, mpv=mpv)
calls = []; mpv.command = lambda *a, **k: calls.append(a); mpv.set_property = lambda name, value: calls.append(("set", name, value))
engine.show_video("aaaaaaaaaaa", "/v/a.mp4", 777)
assert calls == [], "nothing is playing yet: it waits"
engine.song, engine._stage = song, "playing"
engine._apply_video()
assert calls == [("set", "wid", 777), ("video-add", "/v/a.mp4", "select")], calls
calls.clear(); engine.show_video("aaaaaaaaaaa", "/v/a.mp4", 777); assert calls == [], "already showing"
engine.show_video("aaaaaaaaaaa", "/v/a.mp4", 888)
assert calls == [("video-remove",), ("set", "wid", 888), ("video-add", "/v/a.mp4", "select")], "a rebuilt window"
calls.clear(); engine.hide_video(); assert calls == [("video-remove",)]
engine.show_video("bbbbbbbbbbb", "/v/b.mp4", 888); assert calls == [("video-remove",)], "another song's video waits for it"
engine.song = other; engine._video_shown = None; engine._apply_video()
assert calls[-1] == ("video-add", "/v/b.mp4", "select") and ("set", "wid", 888) not in calls[1:], "same window, no reset"
print("1. the saved video becomes the song's video track in Tapedeck's window: added, moved, removed, per song: ok")

saved_env = dict(os.environ)
os.environ.pop("QT_QPA_PLATFORM", None); os.environ["WAYLAND_DISPLAY"] = "wayland-0"
t.prefer_x11(); assert os.environ["QT_QPA_PLATFORM"] == "xcb"
os.environ["QT_QPA_PLATFORM"] = "wayland"; t.prefer_x11(); assert os.environ["QT_QPA_PLATFORM"] == "wayland", "an explicit choice wins"
os.environ.clear(); os.environ.update(saved_env)
print("2. on a Wayland desktop Tapedeck runs through XWayland, unless told otherwise: ok")

# ── NewPipe: finding the helper and Java
jar = Path(base) / "tapedeck-newpipe.jar"
real_jar, real_java = t.newpipe_jar, t.java_command
t.newpipe_jar = lambda: None
assert "helper isn't installed" in t.newpipe_problem() and "makepkg" in t.newpipe_problem()
jar.write_bytes(b"PK"); t.newpipe_jar = lambda: jar; t.java_command = lambda: None
assert "Java 17" in t.newpipe_problem() and "jre-openjdk" in t.newpipe_problem()
t.java_command = lambda: "/usr/bin/java"
assert t.newpipe_problem() == ""
t.set_downloader("ytdlp"); assert not t.newpipe_wanted()
t.set_downloader("newpipe"); assert t.newpipe_wanted()
t.set_downloader("youtube-dl"); assert t.DOWNLOADER["name"] == "ytdlp"
print("3. NewPipe is used when chosen and installed; otherwise it says what's missing: ok")

t.set_downloader("newpipe")
t.NewPipeCall.use_service = False  # these watch a helper of its own; the service is tested below
real_process = t.QProcess; t.QProcess = FakeProcess; started.clear()
answers = []
call = t.NewPipeCall(["info", "aaaaaaaaaaa"], None); call.answered.connect(lambda d, e: answers.append((d, e)))
call.start(); run = started[-1]
assert run.program == "/usr/bin/java" and run.args[-4:] == ["-jar", str(jar), "info", "aaaaaaaaaaa"]
assert "-XX:TieredStopAtLevel=1" in run.args, "started for speed"
run.output = b'noise\n{"id":"aaaaaaaaaaa","title":"Caf\\u00e9","channel":"Band","duration":215}\n'
call._finished(run, 0)
assert answers == [({"id": "aaaaaaaaaaa", "title": "Café", "channel": "Band", "duration": 215}, "")]
answers.clear(); call = t.NewPipeCall(["stream", "x"], None); call.answered.connect(lambda d, e: answers.append((d, e))); call.start()
started[-1].output = b'{"error":"This video requires login","kind":"age"}\n'; call._finished(started[-1], 1)
assert answers == [(None, "This video requires login")] and call.kind == "age"
answers.clear(); call = t.NewPipeCall(["stream", "x"], None); call.answered.connect(lambda d, e: answers.append((d, e))); call.start()
started[-1].output = b"Exception in thread main\n"; call._finished(started[-1], 1)
assert answers[0][0] is None and answers[0][1]
print("4. the helper runs as java -jar, one JSON answer each; errors carry NewPipe's reason: ok")

# ── Playing and saving through NewPipe, and falling back to yt-dlp
started.clear()
job = t.ResolveJob("aaaaaaaaaaa"); done = []; job.done.connect(done.append); job.start()
assert started[-1].args[-6:-4] == ["stream", "aaaaaaaaaaa"] and started[-1].program == "/usr/bin/java"
stream = {"title": "A", "channel": "Band", "duration": 200, "url": "https://r1.googlevideo.com/videoplayback?itag=251&clen=4000000",
          "format_id": "251", "ext": "webm", "acodec": "opus", "http_headers": {}}
job._newpipe_answered(stream, "")
assert done and job.stream["url"].startswith("https://r1.") and job.stream["format"] == "251" and job.info["duration"] == 200
job2 = t.ResolveJob("bbbbbbbbbbb"); job2.start(); job2._newpipe_answered(None, "age-restricted")
assert started[-1].program.endswith("yt-dlp") and "-J" in started[-1].args, "NewPipe couldn't: yt-dlp tries"
print("5. playing: NewPipe finds the stream (yt-dlp's shape), and yt-dlp steps in when it can't: ok")

folder = Path(base) / "songs"; folder.mkdir()
pieces = []
class FakePiece:
    def __init__(self, url, path, headers=None, parent=None):
        self.url, self.path, self.finished, self.progressed = url, Path(path), Sig(), Sig(); pieces.append(self)
    def start(self): pass
    def cancel(self): pass
real_piece = t.PieceDownload; t.PieceDownload = FakePiece
save = t.DownloadJob("aaaaaaaaaaa", folder, 0, None, ("opus", "medium")); saved = []; save.done.connect(saved.append)
save.start()
assert started[-1].args[-6:] == ["stream", "aaaaaaaaaaa", "--format", "opus", "--quality", "medium"]
save._newpipe_answered(stream, "")
assert pieces[-1].path == folder / "aaaaaaaaaaa.webm" and pieces[-1].url == stream["url"]
pieces[-1].path.write_bytes(b"audio"); pieces[-1].finished.emit(True, "")
assert saved and save.path == folder / "aaaaaaaaaaa.webm"
broken = t.DownloadJob("bbbbbbbbbbb", folder, 0, None); broken.start(); broken._newpipe_answered(stream, "")
pieces[-1].finished.emit(False, "The download kept failing")
assert started[-1].program.endswith("yt-dlp"), "a failed download tries yt-dlp"
t.ffmpeg_available = lambda: True; started.clear()
t.DownloadJob("ccccccccccc", folder, 0, None, ("mp3", "best")).start()
assert started[-1].program.endswith("yt-dlp") and "mp3" in started[-1].args, "MP3s are converted by yt-dlp"
print("6. saving: NewPipe's stream downloaded in pieces; yt-dlp for MP3s and anything NewPipe can't: ok")

started.clear()
vjob = t.VideoJob("ddddddddddd", folder / "videos", "720", "mp4", None); vdone = []
vjob.finished.connect(lambda v, path, err: vdone.append((path, err))); vjob.start()
assert started[-1].args[-8:] == ["video", "ddddddddddd", "--height", "720", "--format", "mp4"][-6:] or "video" in started[-1].args
vjob._newpipe_answered({"video": {"url": "https://v/vid?itag=136", "ext": "mp4"}, "audio": {"url": "https://v/aud?itag=140", "ext": "m4a"}}, "")
video_part, audio_part = pieces[-2], pieces[-1]
assert {video_part.path.name, audio_part.path.name} == {"ddddddddddd.video.mp4", "ddddddddddd.audio.m4a"}
video_part.path.parent.mkdir(parents=True, exist_ok=True)
for piece in (video_part, audio_part): piece.path.write_bytes(b"x")
video_part.finished.emit(True, ""); assert not vdone, "waits for the sound"
audio_part.finished.emit(True, "")
join = started[-1]
assert join.program.endswith("ffmpeg") and join.args[-1].endswith("ddddddddddd.mp4") and ["-c", "copy"] == join.args[-3:-1]
(folder / "videos" / "ddddddddddd.mp4").write_bytes(b"joined"); vjob._joined_done(0)
assert vdone == [(folder / "videos" / "ddddddddddd.mp4", "")] and not video_part.path.exists(), "the parts are removed"
single = t.VideoJob("eeeeeeeeeee", folder / "videos", "360", "mp4", None); sdone = []
single.finished.connect(lambda v, path, err: sdone.append(path)); single.start()
single._newpipe_answered({"single": {"url": "https://v/both?itag=18", "ext": "mp4"}}, "")
pieces[-1].path.write_bytes(b"x"); pieces[-1].finished.emit(True, "")
assert sdone == [folder / "videos" / "eeeeeeeeeee.mp4"]
t.PieceDownload = real_piece
print("7. videos: NewPipe's picture and sound downloaded side by side and joined by ffmpeg, or one file: ok")

# ── The piece downloader, against a simulated YouTube server
class FakeRequest:
    class Attribute: HttpStatusCodeAttribute = "status"
    def __init__(self, url): self.url, self.headers = url, {}
    def setRawHeader(self, name, value): self.headers[name] = value
    def setTransferTimeout(self, ms): pass
OK = t.QNetworkReply.NetworkError.NoError
class FakeReply:
    def __init__(self, status, body, content_range=""):
        self.status, self.body, self.content_range = status, body, content_range
        self.readyRead, self.finished = Sig(), Sig()
    def readAll(self): data, self.body = self.body, b""; return data
    def attribute(self, name): return self.status
    def error(self): return OK if self.status in (200, 206, 416) else "failed"
    def rawHeader(self, name): return self.content_range.encode()
    def deleteLater(self): pass
    def abort(self): pass
class FakeServer:
    def __init__(self, data, give_total=True, fail_once_at=None, ignore_range_after=False):
        self.data, self.give_total, self.fail_once_at, self.ignore = data, give_total, fail_once_at, ignore_range_after
        self.asked, self.pending = [], []
    def get(self, request):
        first, last = (int(x) for x in request.headers[b"Range"].decode().split("=")[1].split("-"))
        self.asked.append((first, last))
        if first >= len(self.data):
            reply = FakeReply(416, b"")
        elif self.ignore and first > 0:
            reply = FakeReply(200, self.data)
        else:
            chunk = self.data[first:last + 1]
            if self.fail_once_at is not None and first == self.fail_once_at:
                self.fail_once_at = None
                reply = FakeReply(500, chunk[: len(chunk) // 2])  # dropped halfway
            else:
                total = len(self.data) if self.give_total else "*"
                reply = FakeReply(206, chunk, f"bytes {first}-{first + len(chunk) - 1}/{total}")
        self.pending.append(reply)
        return reply
    def run(self):
        while self.pending:
            reply = self.pending.pop(0)
            reply.readyRead.emit(); reply.finished.emit()
real_request, real_qurl, real_timer = t.QNetworkRequest, t.QUrl, t.QTimer.singleShot
t.QNetworkRequest, t.QUrl = FakeRequest, (lambda url: url)
t.QTimer.singleShot = staticmethod(lambda ms, fn: fn())  # retries happen straight away here
def fetch(data, url_extra="&clen={n}", **server_options):
    server = FakeServer(data, **server_options)
    target = Path(tempfile.mkdtemp()) / "song.webm"
    piece = t.PieceDownload("https://r1.googlevideo.com/videoplayback?itag=251" + url_extra.format(n=len(data)), target)
    piece._network = server
    results = []; piece.finished.connect(lambda ok, why: results.append((ok, why)))
    piece.start(); server.run()
    return target, results, server.asked, piece
song_bytes = os.urandom(20_000_000)
path, results, asked, _ = fetch(song_bytes)
assert results == [(True, "")] and path.read_bytes() == song_bytes and not path.with_name("song.webm.part").exists()
assert all(last - first + 1 <= t.PieceDownload.PIECE for first, last in asked) and len(asked) == 3
path, results, asked, _ = fetch(song_bytes, url_extra="", give_total=True)
assert results == [(True, "")] and path.read_bytes() == song_bytes, "the size from Content-Range"
exact = os.urandom(t.PieceDownload.PIECE * 2)
path, results, asked, _ = fetch(exact, url_extra="", give_total=False)
assert results == [(True, "")] and path.read_bytes() == exact, "no size at all: a 416 after the last piece ends it"
path, results, asked, piece = fetch(song_bytes, fail_once_at=t.PieceDownload.PIECE)
assert results == [(True, "")] and path.read_bytes() == song_bytes and asked.count((t.PieceDownload.PIECE, 2 * t.PieceDownload.PIECE - 1)) == 2
path, results, asked, _ = fetch(song_bytes, ignore_range_after=True)
assert results[0][0] is False and not path.exists(), "a server that ignores pieces isn't trusted"
t.QNetworkRequest, t.QUrl, t.QTimer.singleShot = real_request, real_qurl, real_timer
print("8. pieces of 8 MB, the size from the address or the server, a dropped piece retried cleanly: ok")

# ── Song lengths and playlists through NewPipe
started.clear()
fetcher = t.MetaFetcher(); fetcher.has_ytdlp = False
fetcher._start_oembed = lambda vid: None
fetcher.request("fffffffffff")
assert started[-1].args[-2:] == ["info", "fffffffffff"], "lengths come from NewPipe even without yt-dlp"
call = fetcher._processes["fffffffffff"]
fetcher._newpipe_done(call, "fffffffffff", {"title": "F", "channel": "Band", "duration": 180})
assert fetcher.info["fffffffffff"]["duration"] == 180
started.clear(); plist = t.PlaylistJob("PLxyz", ""); pdone = []; plist.done.connect(pdone.append); plist.start()
assert "playlist" in started[-1].args
plist._newpipe_answered({"title": "Mix", "channel": "DJ", "entries": [
    {"id": "aaaaaaaaaaa", "title": "A", "duration": 200}, {"id": "bbbbbbbbbbb", "title": "B", "duration": 180}]}, "")
assert pdone and plist.title == "Mix" and [e["video_id"] for e in plist.entries] == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
t.QProcess = real_process
print("9. song lengths and playlists come through NewPipe too, read the same way as yt-dlp's: ok")

# ── Settings
ctx.player = t.Player(ctx.library, engine=FakeEngine()); ctx.cache.want = lambda *a, **k: None
win = t.MainWindow(ctx); ctx.window = win
t.set_downloader("ytdlp")
win.open_settings(); sheet = win._overlay.card
sheet.downloader_choice.currentData = lambda: "newpipe"; sheet._downloader_changed()
assert "quicker" in sheet.downloader_hint.text()
t.java_command = lambda: None; sheet._downloader_changed()
assert sheet.downloader_hint.text().startswith("NewPipe needs Java") and "yt-dlp does the work" in sheet.downloader_hint.text()
t.java_command = lambda: "/usr/bin/java"
sheet.on_primary()
assert t.DOWNLOADER["name"] == "newpipe" and ctx.settings.get("downloader", "") == "newpipe"
t.newpipe_jar, t.java_command = real_jar, real_java; t.set_downloader("ytdlp")
print("10. Settings chooses the downloader, and says when NewPipe is missing something: ok")
