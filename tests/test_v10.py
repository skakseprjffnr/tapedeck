import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, stat, sys, tempfile
from pathlib import Path
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
import test_v9
from test_v9 import FakeProcess, started
from test_queue import FakeEngine
print("---- v0.11: audio quality, saving by hand, the sign-in check ----")

# ── The bug in the screenshot: yt-dlp must create the cookie dump itself
real_process = t.QProcess; t.QProcess = FakeProcess; started.clear()
check = t.AccountCheck("firefox", "", "aaaaaaaaaaa", None)
check.start()
dump = Path(check.dump)
assert not dump.exists(), "an existing (empty) file makes yt-dlp stop with 'not a Netscape cookies file'"
assert dump.parent.is_dir() and stat.S_IMODE(dump.parent.stat().st_mode) == 0o700, "a private folder"
assert started[-1].args[started[-1].args.index("--cookies") + 1] == str(dump)
dump.write_text(".youtube.com\tTRUE\t/\tTRUE\t0\tSAPISID\tabc\n")  # what yt-dlp writes as it exits
got = []; check.finished.connect(lambda ok, text: got.append(ok)); check._done(started[-1])
assert got == [True] and not dump.parent.exists(), "the folder with the cookies is deleted"
t.QProcess = real_process
print("1. the sign-in check lets yt-dlp create its cookie file, in a private folder deleted after: ok")

# ── Audio format and quality
cases = {("auto", "best"): [], ("auto", "medium"): ["-S", "abr:128"], ("opus", "best"): ["-S", "acodec:opus"],
         ("aac", "small"): ["-S", "acodec:aac,abr:64"], ("mp3", "medium"): ["-S", "abr:128"]}
for (fmt, quality), sort in cases.items():
    t.set_audio_choice(fmt, quality)
    assert t.stream_format_args() == ["-f", "bestaudio/best", *sort], (fmt, quality, t.stream_format_args())
t.set_audio_choice("mp3", "small"); t.ffmpeg_available = lambda: True
assert t.save_format_args() == ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "64K"]
assert t.stream_format_args() == ["-f", "bestaudio/best", "-S", "abr:64"], "streaming never converts"
t.ffmpeg_available = lambda: False
assert t.save_format_args() == t.stream_format_args(), "without ffmpeg, songs are saved as they come"
t.set_audio_choice("flac", "huge"); assert t.AUDIO_CHOICE == {"format": "auto", "quality": "best"}
print("2. format and quality become yt-dlp's preferences; MP3 converts only when saving, with ffmpeg: ok")

t.set_audio_choice("opus", "medium"); t.QProcess = FakeProcess; started.clear()
t.DownloadJob("bbbbbbbbbbb", Path(base) / "audio", 0).start()
t.ResolveJob("ccccccccccc").start()
t.QProcess = real_process
for process in started:
    assert process.args[process.args.index("-S") + 1] == "acodec:opus,abr:128", process.args
t.set_audio_choice()
print("3. saving and streaming both use the chosen format and quality: ok")

# ── Saving by hand
ctx = t.Ctx(); ctx.player = t.Player(ctx.library, engine=FakeEngine())
lib, cache = ctx.library, ctx.cache
cat = lib.add_category("Gym")
songs = [lib.add_song(f"g{i:010d}", f"G{i}", [cat.id]) for i in range(3)]
cache.set_enabled(False)
pumped = []; cache._pump = lambda: pumped.append(1)
cache.want(songs[0].video_id, t.Priority.BACKGROUND)
assert songs[0].video_id not in cache._queued, "automatic saving is off"
cache.pin([songs[0].video_id, songs[1].video_id])
assert {songs[0].video_id, songs[1].video_id} <= set(cache._queued) and ctx.settings.get("pinned_songs", []) == sorted(cache.pinned)
assert cache._queued[songs[0].video_id] == t.Priority.UPCOMING, "ahead of the background queue"
cache.set_enabled(True); cache.set_enabled(False)
assert songs[0].video_id in cache._queued, "switching saving off spares songs saved by hand"
saved = Path(base) / "keep.webm"; saved.write_bytes(b"x"); cache.files[songs[2].video_id] = saved
cache.pinned.add(songs[2].video_id)
cache.unpin([songs[2].video_id])
assert not saved.exists() and songs[2].video_id not in cache.files, "with saving off, unpinning deletes the copy"
cache.keep_only({songs[1].video_id})
assert cache.pinned == {songs[1].video_id}, "songs that leave the library aren't pinned any more"
again = t.AudioCache(Path(base) / "audio2", ctx.settings)
assert again.pinned == {songs[1].video_id}, "pins survive a restart"
print("4. saving by hand: queued even with saving off, kept when it's switched off, remembered: ok")

win = t.MainWindow(ctx); ctx.window = win
cache.pinned.clear()
win.save_category(cat.id)
assert cache.pinned == {s.video_id for s in songs} and win.toast.text() == "Saving 3 songs from Gym"
for s in songs: cache.files[s.video_id] = saved
win.save_category(cat.id)
assert win.toast.text() == "The songs in Gym are saved already"
win.save_songs([songs[0].video_id], "the song"); assert win.toast.text() == "The song is saved already"
del cache.files[songs[0].video_id]
win.save_songs([songs[0].video_id], "the song"); assert win.toast.text() == "Saving the song"
win.save_category(cat.id, keep=False)
assert not cache.pinned and win.toast.text() == "Deleted the saved copies of the songs in Gym"
assert t.category_videos(lib, cat.id) == [lib.song(sid).video_id for sid in cat.song_ids] and t.category_videos(lib, "nope") == []
print("5. Save all on a category (menus and its page) and Save on a song, with clear messages: ok")

win.open_settings(); sheet = win._overlay.card
choices = []; sheet.submitted.connect(choices.append)
sheet.format_choice.currentData = lambda: "aac"; sheet.quality_choice.currentData = lambda: "small"
sheet.on_primary()
assert choices[-1]["format"] == "aac" and choices[-1]["quality"] == "small" and set(choices[-1]) >= {"accent", "saving", "browser", "cookie_file", "format", "quality", "theme", "folder", "add_audio", "add_video", "video_quality", "video_format"}
assert t.AUDIO_CHOICE == {"format": "aac", "quality": "small"}
assert ctx.settings.get("audio_format", "") == "aac" and ctx.settings.get("audio_quality", "") == "small"
t.set_audio_choice()
print("6. the audio choice in Settings is applied and remembered: ok")
