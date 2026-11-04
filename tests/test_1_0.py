import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import json, os, sys, tempfile, time
from pathlib import Path
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
from test_v9 import FakeProcess, started, Sig
from test_queue import FakeEngine
print("---- 1.0: one job base, safe saving, one copy at a time, safe moves, one NewPipe helper ----")

# ── The yt-dlp jobs share their plumbing and keep their own words
real_process = t.QProcess; t.QProcess = FakeProcess
for job, needs, slow in ((t.ResolveJob("aaaaaaaaaaa"), "Playback needs yt-dlp", "took too long to answer"),
                         (t.DownloadJob("aaaaaaaaaaa", Path(base), 0), "Saving songs needs yt-dlp", "Saving the song took too long"),
                         (t.PlaylistJob("PLx"), "Importing needs yt-dlp", "took too long to list the playlist")):
    done = []; job.done.connect(done.append)
    job._start_ytdlp(); process = started[-1]
    assert process.program.endswith("yt-dlp") and job._timer.isActive() if hasattr(job._timer, "isActive") else True
    job._start_failed(process, t.QProcess.ProcessError.FailedToStart)
    assert done and job.error.startswith(needs), (type(job).__name__, job.error)
    done.clear(); job.error = ""; job._start_ytdlp(); job._timed_out()
    assert done and slow in job.error, (type(job).__name__, job.error)
quiet = t.PlaylistJob("PLx"); quiet._start_ytdlp(); quiet.cancel()
assert quiet.cancelled and quiet._process is None
print("1. yt-dlp jobs share starting, timing out and cancelling, each with its own messages: ok")

# ── The library: a failed save says so and keeps your changes; daily backups
ctx = t.Ctx(); lib = ctx.library
cat = lib.add_category("Gym"); lib.add_song("aaaaaaaaaaa", "A", [cat.id]); lib.flush()
reasons = []; lib.saveFailed.connect(reasons.append)
real_replace = t.replace_file
def full_disk(tmp, path): raise OSError(28, "No space left on device")
t.replace_file = full_disk
lib.add_song("bbbbbbbbbbb", "B", [cat.id]); lib.save()
assert reasons and set(reasons) == {"No space left on device"}
assert any(song.video_id == "bbbbbbbbbbb" for song in lib.songs.values()), "kept in memory"
t.replace_file = real_replace; lib.save()
assert "bbbbbbbbbbb" in lib.path.read_text(), "saved once it worked again"
backups = lib.path.parent / "backups"; backups.mkdir(exist_ok=True)
for day in range(1, 10):
    (backups / f"library-2025-01-0{day}.json").write_text("{}")
lib.backup()
kept = sorted(p.name for p in backups.glob("library-*.json"))
assert len(kept) == 7 and kept[-1] == f"library-{time.strftime('%Y-%m-%d')}.json" and "library-2025-01-01.json" not in kept
print("2. a library that can't be written says why and keeps the changes; a daily backup, seven kept: ok")

# ── One Tapedeck at a time
class FakeLock:
    held = False
    def __init__(self, path): self.path = path
    def setStaleLockTime(self, ms): self.stale = ms
    def tryLock(self, ms):
        if FakeLock.held: return False
        FakeLock.held = True; return True
class FakeServer:
    removed = []
    def __init__(self): self.listening = None; self.newConnection = Sig()
    @staticmethod
    def removeServer(name): FakeServer.removed.append(name)
    def listen(self, name): self.listening = name; return True
sent = []
class FakeSocket:
    def connectToServer(self, name): self.name = name
    def waitForConnected(self, ms): return True
    def write(self, data): sent.append((self.name, data))
    def waitForBytesWritten(self, ms): return True
    def disconnectFromServer(self): pass
real = (t.QLockFile, t.QLocalServer, t.QLocalSocket)
t.QLockFile, t.QLocalServer, t.QLocalSocket = FakeLock, FakeServer, FakeSocket
first = t.claim_single_instance()
assert first is not None and first[0].stale == 0 and first[1].listening == t.INSTANCE_NAME and FakeServer.removed == [t.INSTANCE_NAME]
second = t.claim_single_instance()
assert second is None and sent == [(t.INSTANCE_NAME, b"show\n")], "the second one asks the first to come forward"
t.QLockFile, t.QLocalServer, t.QLocalSocket = real
print("3. one Tapedeck at a time: a second one brings the first forward and quits: ok")

# ── Moving the songs folder: nothing new starts, and quitting waits
ctx.player = t.Player(ctx.library, engine=FakeEngine())
win = t.MainWindow(ctx); ctx.window = win
cache = ctx.cache
cache.moving = True
cache._heap.clear(); cache._queued.clear()
cache.want("ccccccccccc", t.Priority.NOW)
assert "ccccccccccc" not in cache._active, "no download starts mid-move"
videos = ctx.videos
class FakeVideoJob:
    def __init__(self, vid, folder, quality, fmt, parent=None):
        self.video_id, self.quality, self.fmt = vid, quality, fmt
        self.progressed, self.finished = Sig(), Sig(); self.cancelled = False
    def start(self): pass
    def cancel(self): self.cancelled = True
real_video_job = t.VideoJob; t.VideoJob = FakeVideoJob
videos.download("ddddddddddd", "720", "mp4"); running = videos.jobs["ddddddddddd"]
videos.pause(); assert running.cancelled and not videos.jobs
videos.download("eeeeeeeeeee", "360", "mp4"); assert not videos.jobs, "waits while paused"
videos._finished("ddddddddddd", None, "cancelled"); assert "ddddddddddd" not in videos.errors, "a cancelled one doesn't count as failed"
class Event:
    def __init__(self): self.ignored = False
    def ignore(self): self.ignored = True
event = Event(); closed = []
real_close = t.QMainWindow.closeEvent
t.QMainWindow.closeEvent = lambda self, e: closed.append(1)
win.closeEvent(event)
assert event.ignored and win._close_after_move and not closed, "closing waits for the move"
cache.moving = False
real_single = t.QTimer.singleShot; later = []; t.QTimer.singleShot = staticmethod(lambda ms, fn: later.append(fn))
def closer(): pass
win.close = closer  # the Qt stand-in makes a new object for each look at win.close
win._songs_moved(True, "Moved")
assert set(videos.jobs) == {"ddddddddddd", "eeeeeeeeeee"}, "videos start again after the move"
assert later and later[-1] is closer, "and the window closes, as asked"
t.QTimer.singleShot = real_single; t.QMainWindow.closeEvent = real_close; t.VideoJob = real_video_job
print("4. while the songs folder moves: no new downloads, videos wait, quitting waits for it: ok")

# ── One NewPipe helper for every lookup
jar = Path(base) / "tapedeck-newpipe.jar"; jar.write_bytes(b"PK")
t.newpipe_jar, t.java_command = (lambda: jar), (lambda: "/usr/bin/java")
t.set_downloader("newpipe"); t.NewPipeCall.use_service = True
class Helper(FakeProcess):
    def __init__(self, parent=None):
        super().__init__(parent); self.written = []; self.out = b""; self.closed = False
        self.readyReadStandardOutput = Sig(); self.finished = Sig()
    def waitForStarted(self, ms): return True
    def write(self, data): self.written.append(data.decode())
    def readAllStandardOutput(self): data, self.out = self.out, b""; return data
    def closeWriteChannel(self): self.closed = True
    def waitForFinished(self, ms): return True
    def say(self, text): self.out += text.encode(); self.readyReadStandardOutput.emit()
t.QProcess = Helper; started.clear()
service = t.newpipe_service()
got = {}
calls = [t.NewPipeCall(["info", vid]) for vid in ("aaaaaaaaaaa", "bbbbbbbbbbb")]
for call in calls:
    call.answered.connect(lambda data, err, c=call: got.setdefault(c.args[1], (data, err))); call.start()
helpers = [p for p in started if "serve" in p.args]
assert len(helpers) == 1 and helpers[0].args[-3:] == ["-jar", str(jar), "serve"], "Java starts once"
helper = helpers[0]
assert helper.written == ["1\tinfo\taaaaaaaaaaa\n", "2\tinfo\tbbbbbbbbbbb\n"]
helper.say('0\t{"ready":true}\nSLF4J: some library noise\n2\t{"title":"B","duration":90}\n1\t{"error":"Sign in to confirm your age","kind":"age"}\n')
assert got["bbbbbbbbbbb"] == ({"title": "B", "duration": 90}, "") and got["aaaaaaaaaaa"] == (None, "Sign in to confirm your age")
assert calls[0].kind == "age" and not service.pending
partial = t.NewPipeCall(["stream", "ccccccccccc"]); partial.start()
helper.say('3\t{"url":"https://r1.googlevideo.com/x"')  # half a line so far
assert service.pending, "waits for the rest of the line"
helper.say(',"format_id":"251"}\n'); assert not service.pending
slow = t.NewPipeCall(["info", "ddddddddddd"]); slow_answers = []; slow.answered.connect(lambda d, e: slow_answers.append(e)); slow.start()
slow.kill(); assert slow_answers == ["NewPipe took too long."] and not service.pending
helper.say('4\t{"title":"late"}\n'); assert slow_answers == ["NewPipe took too long."], "a late answer is ignored"
stranded = t.NewPipeCall(["info", "eeeeeeeeeee"]); stranded.start(); started.clear()
service._started_at = time.monotonic() - 60
helper.finished.emit(0, None)
assert service.process is None and any(p.args[-2:] == ["info", "eeeeeeeeeee"] for p in started), "a lookup caught by a crash runs on its own"
for attempt in range(2):
    t.NewPipeCall(["info", "fffffffffff"]).start()
    service._started_at = time.monotonic(); service.process.finished.emit(1, None)
started.clear(); t.NewPipeCall(["info", "ggggggggggg"]).start()
assert not any("serve" in p.args for p in started) and any(p.args[-2:] == ["info", "ggggggggggg"] for p in started), "gives up on it for a while"
service._broken_until = 0; t.NewPipeCall(["info", "hhhhhhhhhhh"]).start(); live = service.process
service.shutdown(); assert live.closed and service.process is None
t.QProcess = real_process; t.set_downloader("ytdlp")
print("5. one NewPipe helper answers every lookup: matched by number, noise ignored, crashes and stalls handled: ok")
