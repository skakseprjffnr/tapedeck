import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import itertools, json, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, HERE)
from fakes import FakeProcess, FakeTimer, t
t.QProcess = FakeProcess

class FakeMpv(t.QObject):
    received = t.Signal(object); ready = t.Signal(); died = t.Signal(str)
    def __init__(self):
        super().__init__(); self.sent, self.callbacks, self.running = [], {}, True
        self.volume, self.muted, self._ids, self.quitted = 80, False, itertools.count(1), False
    def command(self, *args, callback=None):
        rid = next(self._ids); self.sent.append((rid, list(args)))
        if callback: self.callbacks[rid] = callback
        return rid
    def set_property(self, name, value): return self.command("set_property", name, value)
    def start(self): self.running = True
    def quit(self): self.quitted = True
    def last(self, name): return [s for s in self.sent if s[1][0] == name][-1]
    def names(self): return [s[1][0] if s[1][0] != "set_property" else "set:" + s[1][1] for s in self.sent]
    def reply(self, rid, entry=None, error="success"):
        self.callbacks.pop(rid)({"request_id": rid, "error": error,
                                 "data": {"playlist_entry_id": entry} if entry is not None else None})
    def emit(self, **message): self.received.emit(message)

base = Path(tempfile.mkdtemp())
def setup():
    FakeProcess.all.clear()
    folder = base / f"audio{len(list(base.iterdir()))}"; folder.mkdir()
    settings = t.Settings(base / "settings.json")
    cache = t.AudioCache(folder, settings)
    mpv = FakeMpv()
    eng = t.SongEngine(cache, settings, mpv=mpv)
    for name in ("_wait", "_next_timer", "_watchdog", "_persist"): setattr(eng, name, FakeTimer())
    ev = []
    eng.phaseChanged.connect(lambda sid, ph: ev.append(("phase", sid, ph)))
    for sig in ("advanced", "ended"): getattr(eng, sig).connect(lambda sid, s=sig: ev.append((s, sid)))
    eng.failed.connect(lambda sid, msg: ev.append(("failed", sid, msg)))
    eng.notice.connect(lambda msg: ev.append(("notice", msg)))
    return folder, cache, mpv, eng, ev

def song(vid, duration=200):
    return t.Song(id="s-" + vid, video_id=vid, title=vid.upper()[:4], duration=duration)
def save(folder, cache, vid):
    path = folder / f"{vid}.webm"; path.write_bytes(b"audio" * 100); cache._remember(vid, path); return path
def yt(vid, wait=5.0):
    url = f"https://rr1---sn.googlevideo.com/videoplayback?id={vid}&ip=1.2.3.4"
    fmt = {"format_id": "251", "url": url, "acodec": "opus", "vcodec": "none", "protocol": "https",
           "available_at": time.time() + wait, "http_headers": {"User-Agent": "UA/9", "Referer": "https://www.youtube.com/"}}
    return json.dumps({"id": vid, "title": "T", "duration": 200, "format_id": "251", "url": url, "formats": [fmt]}).encode()
def lookups(): return [p for p in FakeProcess.all if p.program == "yt-dlp" and "-J" in p.args]
def downloads(): return [p for p in FakeProcess.all if p.program == "yt-dlp" and "--print" in p.args]

# ── 1. A saved song: one loadfile, no yt-dlp, no wait
folder, cache, mpv, eng, ev = setup()
a = song("aaaaaaaaaaa"); path_a = save(folder, cache, a.video_id)
eng.play(a)
rid, args = mpv.last("loadfile")
assert args == ["loadfile", str(path_a), "replace"] and not lookups() and not downloads()
assert not eng.slow_start and eng._wait.ms is None, "nothing to wait for"
mpv.reply(rid, entry=1)
mpv.emit(event="start-file", playlist_entry_id=1); mpv.emit(event="file-loaded"); mpv.emit(event="playback-restart")
assert ev[-1] == ("phase", a.id, "playing")
print("1. saved song → a single loadfile, playing on mpv's first frame (no yt-dlp, no wait): ok")

# ── 2. The next saved song is queued inside mpv → no gap
b = song("bbbbbbbbbbb"); path_b = save(folder, cache, b.video_id)
eng.set_next(b)
rid_b, args_b = mpv.last("loadfile")
assert args_b == ["loadfile", str(path_b), "append"] and mpv.names()[-2] == "playlist-clear", "mpv keeps just [current, next]"
mpv.reply(rid_b, entry=2)
mpv.emit(event="end-file", playlist_entry_id=1, reason="eof")
assert ev[-1] == ("phase", a.id, "playing"), "a's end is not the end: b is queued"
mpv.emit(event="start-file", playlist_entry_id=2)
assert ev[-1] == ("advanced", b.id) and eng.song is b and eng.next_song is None and eng.position == 0.0
c = song("ccccccccccc"); save(folder, cache, c.video_id)
eng.set_next(c); rid_c, _ = mpv.last("loadfile"); mpv.reply(rid_c, entry=3)
d = song("ddddddddddd"); path_d = save(folder, cache, d.video_id)
eng.set_next(d)                                       # the queue changed: swap the queued song
assert mpv.names()[-2:] == ["playlist-clear", "loadfile"] and mpv.last("loadfile")[1][1] == str(path_d)
mpv.reply(mpv.last("loadfile")[0], entry=4)
mpv.emit(event="start-file", playlist_entry_id=3)     # the swapped-out entry: ignored
assert eng.song is b
mpv.emit(event="end-file", playlist_entry_id=2, reason="eof"); mpv.emit(event="start-file", playlist_entry_id=4)
assert ev[-1] == ("advanced", d.id)
eng.set_next(None); mpv.emit(event="end-file", playlist_entry_id=4, reason="eof")
assert ev[-1] == ("ended", d.id) and eng.song is None
print("2. next song queued in mpv, transitions without a gap, follows queue changes: ok")

# ── 3. Switching songs: instant for saved songs, stale mpv events ignored
folder, cache, mpv, eng, ev = setup()
a, b = song("aaaaaaaaaaa"), song("bbbbbbbbbbb")
save(folder, cache, a.video_id); save(folder, cache, b.video_id)
eng.play(a); ra = mpv.last("loadfile")[0]
eng.play(b); rb = mpv.last("loadfile")[0]              # clicked before mpv even answered
mpv.reply(ra, entry=1); mpv.reply(rb, entry=2)
mpv.emit(event="end-file", playlist_entry_id=1, reason="eof")
mpv.emit(event="end-file", playlist_entry_id=1, reason="error", file_error="whatever")
assert eng.song is b and not any(e[0] in ("ended", "failed") for e in ev)
mpv.emit(event="end-file", playlist_entry_id=2, reason="stop")
assert eng.song is b, "a stop we caused isn't an ending"
print("3. rapid switching: superseded files' events are ignored: ok")

# ── 4. A song that isn't saved yet: stream after YouTube's wait, save it for next time
folder, cache, mpv, eng, ev = setup()
u = song("uuuuuuuuuuu")
eng.play(u)
assert mpv.names()[-1] == "stop" and eng.slow_start
assert downloads() and downloads()[-1].args[-1].endswith(u.video_id), "saved for next time"
job = lookups()[-1]; job.out = yt(u.video_id, wait=5.0); job.exit(0)
assert 5000 <= eng._wait.ms <= 5500, eng._wait.ms
eng._load_pending_stream()
assert mpv.names()[-3:] == ["set:user-agent", "set:http-header-fields", "loadfile"]
assert mpv.last("set_property")[1] == ["set_property", "http-header-fields", ["Referer: https://www.youtube.com/"]]
assert mpv.last("loadfile")[1][1].startswith("https://rr1---sn.googlevideo.com/") and eng.source_kind == "stream"
print("4. unsaved song streams after YouTube's wait, and gets saved meanwhile: ok")

# ── 5. YouTube refuses the stream → save first, then play (and for later songs too)
mpv.reply(mpv.last("loadfile")[0], entry=1)
mpv.emit(event="log-message", prefix="ffmpeg", level="error", text="https: HTTP error 403 Forbidden\n")
mpv.emit(event="end-file", playlist_entry_id=1, reason="error", file_error="loading failed")
assert eng.prefer_download and ev[-1][0] == "notice" and eng._stage == "saving"
p = downloads()[-1]; saved_path = folder / f"{u.video_id}.webm"; saved_path.write_bytes(b"x" * 99)
p.out = (str(saved_path) + "\n").encode(); p.exit(0)
assert mpv.last("loadfile")[1] == ["loadfile", str(saved_path), "replace"]
v = song("vvvvvvvvvvv"); n = len(lookups()); eng.play(v)
assert len(lookups()) == n and eng._stage == "saving", "no streaming attempt once YouTube refuses"
print("5. 403 on the stream → saved first, then played from disk: ok")

# ── 6. A damaged saved copy is deleted and the song streams instead
folder, cache, mpv, eng, ev = setup()
a = song("aaaaaaaaaaa"); path_a = save(folder, cache, a.video_id)
eng.play(a); mpv.reply(mpv.last("loadfile")[0], entry=1)
mpv.emit(event="end-file", playlist_entry_id=1, reason="error", file_error="unrecognized file format")
assert not path_a.exists() and cache.path_for(a.video_id) is None and eng._stage == "resolving"
lookups()[-1].err = b"ERROR: [youtube] a: Video unavailable\n"; lookups()[-1].exit(1)
assert ev[-1] == ("failed", a.id, "This video is no longer available on YouTube.")
print("6. damaged saved copy → deleted, streams instead; real errors reported: ok")

# ── 7. Pause, seek, volume
folder, cache, mpv, eng, ev = setup()
a = song("aaaaaaaaaaa", duration=180); save(folder, cache, a.video_id)
eng.play(a); mpv.reply(mpv.last("loadfile")[0], entry=1); mpv.emit(event="playback-restart")
eng.toggle_pause(); assert eng.paused and mpv.last("set_property")[1] == ["set_property", "pause", True]
eng.seek(500); assert mpv.last("seek")[1] == ["seek", 179.5, "absolute"], "clamped to the song"
eng.seek(-4); assert mpv.last("seek")[1] == ["seek", 0.0, "absolute"]
eng.set_volume(55); assert mpv.last("set_property")[1] == ["set_property", "volume", 55] and eng._persist.isActive()
eng.set_muted(True); eng._save_volume()
saved = t.Settings(base / "settings.json"); assert saved.get("volume", 0) == 55 and saved.get("muted", False) is True
mpv.emit(event="property-change", name="volume", data=30.0)   # e.g. from media keys
assert eng.volume == 30 and mpv.volume == 30, "mpv's own changes are followed and used on restart"
b = song("bbbbbbbbbbb"); save(folder, cache, b.video_id); eng.play(b)
assert mpv.names()[-2:] == ["set:pause", "loadfile"] and mpv.last("set_property")[1][2] is False and not eng.paused
print("7. pause, seek (clamped), volume and mute (remembered): ok")

# ── 8. Near the end, an unsaved next song is looked up so it can still start quickly
folder, cache, mpv, eng, ev = setup()
a = song("aaaaaaaaaaa", duration=200); save(folder, cache, a.video_id); n = song("nnnnnnnnnnn")
eng.play(a); mpv.reply(mpv.last("loadfile")[0], entry=1); mpv.emit(event="playback-restart")
eng.set_next(n); before = len(lookups())
mpv.emit(event="property-change", name="time-pos", data=100.0); assert len(lookups()) == before
mpv.emit(event="property-change", name="time-pos", data=180.0); assert len(lookups()) == before + 1
job = lookups()[-1]; job.out = yt(n.video_id, wait=-1); job.exit(0)
assert mpv.last("loadfile")[1][1].startswith("https://") and mpv.last("loadfile")[1][2] == "append"
print("8. close to the end, an unsaved next song is looked up and queued: ok")

# ── 9. mpv dying mid-song is reported; the next play restarts it
mpv.emit(event="property-change", name="time-pos", data=190.0)
mpv.died.emit("mpv stopped unexpectedly.")
assert ev[-1] == ("failed", a.id, "mpv stopped unexpectedly.") and eng.song is None
print("9. mpv crash mid-song reported: ok")
