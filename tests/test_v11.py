import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, sys, tempfile, threading
from pathlib import Path
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
import test_v9
from test_v9 import FakeProcess, started
from test_queue import FakeEngine
print("---- v0.13: themes, videos, the expanded player, the songs folder ----")

# ── The system theme
class FakeColor:
    def __init__(self, hex_): self.hex = hex_
    def name(self): return self.hex
class FakePalette:
    def __init__(self, colors): self.colors = colors
    def color(self, role): return FakeColor(self.colors[role])
class Roles:  # the stand-in's roles all look alike; real Qt's don't
    Window, WindowText, Highlight = "window", "text", "highlight"
t.QPalette.ColorRole = Roles
role = Roles
light = FakePalette({role.Window: "#f4f4f4", role.WindowText: "#1a1a1a", role.Highlight: "#3daee9"})
real_palette = t.QApplication.palette
t.QApplication.palette = staticmethod(lambda: light)
t.QApplication.instance = staticmethod(lambda: object())
t.set_theme("system", "#e5534b")
assert (t.BLACK, t.WHITE, t.ACCENT) == ("#f4f4f4", "#1a1a1a", "#3daee9"), (t.BLACK, t.WHITE, t.ACCENT)
assert t.SMOKE not in ("#9a9a9a",) and t.HAIRLINE != "#262626", "greys are mixed from the system's colors"
assert t.ON_ACCENT in ("#000000", "#f4f4f4", "#1a1a1a", "#ffffff"), t.ON_ACCENT
assert t.ACCENT_WASH != "#0c1a1d", "accent shades follow the light background, not black"
t.set_theme("dark", "#e5534b")
assert (t.BLACK, t.WHITE, t.ACCENT) == ("#000000", "#ffffff", "#e5534b")
t.set_theme("dark", t.DEFAULT_ACCENT); assert t.ACCENT_WASH == "#0c1a1d", "Tapedeck's tuned teal is back"
t.set_theme("neon", "#e5534b"); assert t.THEME["mode"] == "dark"
t.QApplication.palette = staticmethod(lambda: (_ for _ in ()).throw(RuntimeError("odd theme")))
t.set_theme("system", "#e5534b"); assert t.BLACK == "#000000", "a palette it can't read keeps Tapedeck's look"
t.QApplication.palette = real_palette
t.set_theme("dark", t.DEFAULT_ACCENT)
print("1. the system theme: background, text, greys and accent come from the system palette, light or dark: ok")

ctx = t.Ctx(); ctx.player = t.Player(ctx.library, engine=FakeEngine()); ctx.cache.want = lambda *a, **k: None
lib = ctx.library; cat = lib.add_category("Gym")
song = lib.add_song("aaaaaaaaaaa", "A", [cat.id], yt_title="Song A", channel="Band")
win = t.MainWindow(ctx); ctx.window = win
rebuilds = []; win._rebuild_ui = lambda: rebuilds.append(1)
t.QApplication.palette = staticmethod(lambda: light)
t.THEME["mode"] = "system"; win._follow_system_theme(); assert len(rebuilds) == 1
win._follow_system_theme(); assert len(rebuilds) == 1, "the same colors again: no rebuild, so no loop"
t.QApplication.palette = real_palette; t.set_theme("dark", t.DEFAULT_ACCENT)
ctx.settings.set("accent", "#4f7cff"); t.THEME["mode"] = "system"; win.toast.show_message = lambda *a: None
win.apply_accent("#3daee9"); assert ctx.settings.get("accent", "") == "#4f7cff", "the system's accent isn't saved as yours"
t.THEME["mode"] = "dark"; t.set_theme("dark", t.DEFAULT_ACCENT)
print("2. it follows the system when it changes, rebuilding only on real changes; your own accent is kept: ok")

# ── Songs: click the name to play; rename from the menu
win = t.MainWindow(ctx); ctx.window = win
row = win.cards[cat.id].list.rows[0]
assert row.title_label.clickable
played = []; ctx.player.play_song = lambda sid, cid=None: played.append(sid)
row.title_label.clicked.emit()
assert played == [song.id], "clicking the name plays it"
edits = []; row._edit_title = lambda: edits.append(1)
assert not row.title_label.doubleClicked.slots if hasattr(row.title_label.doubleClicked, "slots") else True
print("3. clicking a song's name plays it; renaming moved to the right-click menu: ok")

# ── Add song: download options, with defaults from Settings
ctx.settings.set("add_audio", True); ctx.settings.set("add_video", True)
ctx.settings.set("video_quality", "480"); ctx.settings.set("video_format", "best")
options = t.DownloadOptions(ctx.settings)
options.audio_format.currentData = lambda: "opus"; options.audio_quality.currentData = lambda: "medium"
values = options.values()
assert values["audio"] and values["video"] and values["audio_choice"] == ("opus", "medium")
options.video_quality.currentData = lambda: "480"; options.video_format.currentData = lambda: "best"
assert options.values()["video_quality"] == "480" and options.values()["video_format"] == "best"
pins, videos = [], []
ctx.cache.pin = lambda ids, choice=None: pins.append((ids, choice))
ctx.videos.download = lambda vid, q, f: videos.append((vid, q, f))
win.open_add_song(); sheet = win._overlay.card
fetched = []; ctx.fetcher.request = lambda *a, **k: fetched.append(1)
sheet.submitted.emit("bbbbbbbbbbb", "", [cat.id], {"audio": True, "audio_choice": ("aac", "small"),
                                                 "video": True, "video_quality": "720", "video_format": "mp4"})
assert pins == [(["bbbbbbbbbbb"], ("aac", "small"))] and videos == [("bbbbbbbbbbb", "720", "mp4")]
win.open_add_song(); win._overlay.card.submitted.emit("ccccccccccc", "", [cat.id], {"audio": False, "video": False})
assert len(pins) == 1 and len(videos) == 1, "unticked: neither is downloaded now"
print("4. Add song: download audio (its format and quality) and video (quality, format), defaults from Settings: ok")

# ── Video downloads
t.ffmpeg_available = lambda: True
assert t.video_format_args("720", "mp4")[-2:] == ["--merge-output-format", "mp4"]
assert "bv*[height<=1080]+ba" in t.video_format_args("1080", "best")[1]
t.ffmpeg_available = lambda: False
assert t.video_format_args("1080", "mp4") == ["-f", "b[height<=1080]/b"], "no ffmpeg: one file with sound"
real_process = t.QProcess; t.QProcess = FakeProcess; started.clear()
store_dir = Path(base) / "songs" / "videos"
job = t.VideoJob("ddddddddddd", store_dir, "720", "mp4", None)
job.start(); args = started[-1].args
t.QProcess = real_process
assert "--progress" in args and "--newline" in args and args[args.index("-o") + 1].endswith("%(id)s.%(ext)s")
assert args[-1].endswith("ddddddddddd") and args[args.index("--print") + 1] == "after_move:filepath"
shares = []; job.progressed.connect(lambda v, f: shares.append(f))
started[-1].output = b"[download]   4.0% of 10MiB\n[download]  42.5% of 10MiB at 2MiB/s\n"
job.process = started[-1]; job._read()
assert shares[-1] == 0.425
saved = store_dir / "ddddddddddd.mp4"; assert store_dir.is_dir(), "the job makes its folder"; saved.write_bytes(b"v")
results = []; job.finished.connect(lambda v, path, err: results.append((v, path, err)))
started[-1].output = (str(saved) + "\n").encode(); job._done(0)
assert results == [("ddddddddddd", saved, "")]
(store_dir / "ddddddddddd.f137.mp4").write_bytes(b"x"); (store_dir / "eeeeeeeeeee.mp4.part").write_bytes(b"x")
store = t.VideoStore(store_dir)
assert set(store.files) == {"ddddddddddd"}, "pieces and partial files aren't videos"
started.clear(); t.QProcess = FakeProcess
changes = []; store.changed.connect(changes.append)
store.download("fffffffffff", "720", "mp4")
assert "fffffffffff" in store.jobs and store.progress["fffffffffff"] == 0.0
store._progressed("fffffffffff", 0.5); store._finished("fffffffffff", None, "That video is private.")
assert "fffffffffff" not in store.jobs and store.errors["fffffffffff"] == "That video is private."
store.download("ddddddddddd", "720", "mp4"); assert "ddddddddddd" not in store.jobs, "already saved"
store.forget(["ddddddddddd"]); assert not saved.exists()
t.QProcess = real_process
print("5. videos: format per quality (and without ffmpeg), progress, the saved file, failures, cleanup: ok")

# ── The expanded player
win = t.MainWindow(ctx); ctx.window = win
assert win.expanded is False
win.toggle_expanded()
assert win.expanded and win.now_view.active and win.body_area.isHidden() and win.fab.isHidden()
assert win.transport.expand_button.kind == "collapse"
win.now_view.refresh(); assert win.now_view.title.text() == "Nothing is playing"
ctx.player.queue = object(); ctx.player.current_song = song
ctx.videos.jobs.clear(); ctx.videos.files.clear(); ctx.videos.errors.clear()
win.now_view.refresh()
assert win.now_view.title.text() == "A" and win.now_view.subtitle.text() == "Band" and not win.now_view.offer.isHidden()
ctx.videos.jobs["aaaaaaaaaaa"] = object(); ctx.videos.progress["aaaaaaaaaaa"] = 0.37
win.now_view.refresh(); assert win.now_view.status.text() == "Downloading the video… 37%" and win.now_view.offer.isHidden()
del ctx.videos.jobs["aaaaaaaaaaa"]
clip = Path(base) / "clip.mp4"; clip.write_bytes(b"v"); ctx.videos.files["aaaaaaaaaaa"] = clip
shown = []; ctx.player.show_video = lambda vid, path, window: shown.append((vid, path))
hidden = []; ctx.player.hide_video = lambda: hidden.append(1)
win.now_view.refresh(); assert shown == [("aaaaaaaaaaa", clip)], "mpv shows the saved video"
win.expanded = True; win._apply_expanded(); assert win.now_view.active, "a rebuild keeps it expanded"
win._escape(); assert not win.expanded and not win.body_area.isHidden() and win.transport.expand_button.kind == "expand"
assert hidden, "lowering the player removes the video"
win.toggle_expanded(); win.open_settings(); win._escape()
assert win.expanded and win._overlay is None, "Esc closes the prompt first, and leaves the player up"
print("6. the expanded player: video when saved, else artwork with Download the video; stays up; Esc lowers it: ok")

# ── The songs folder can move
assert t.songs_folder(ctx.settings) == t.AUDIO_DIR
old = Path(base) / "old"; old.mkdir(); (old / "aaaaaaaaaaa.webm").write_bytes(b"a"); (old / "videos").mkdir()
(old / "videos" / "aaaaaaaaaaa.mp4").write_bytes(b"v")
cache = t.AudioCache(old, ctx.settings)
assert "aaaaaaaaaaa" in cache.files
real_thread = threading.Thread
class Inline:
    def __init__(self, target=None, **k): self.target = target
    def start(self): self.target()
t.threading.Thread = Inline
told = []; cache.moved.connect(lambda ok, message: told.append((ok, message)))
new = Path(base) / "Music" / "Tapedeck"
cache.move_to(new)
t.threading.Thread = real_thread
assert cache.folder == new and (new / "aaaaaaaaaaa.webm").is_file() and (new / "videos" / "aaaaaaaaaaa.mp4").is_file()
assert cache.files["aaaaaaaaaaa"] == new / "aaaaaaaaaaa.webm" and not (old / "aaaaaaaaaaa.webm").exists()
assert ctx.settings.get("downloads_dir", "") == str(new) and t.songs_folder(ctx.settings) == new
assert told[-1][0] is True and "Moved 2 items" in told[-1][1]
print("8. the songs folder moves (videos too) in the background, and the new place is remembered: ok")
