import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import base64, json, os, random, sys, tempfile, zlib
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
from fakes import FakeProcess
t.missing_tools = lambda: ""
from test_queue import FakeEngine
print("---- v0.6 ----")
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
rng = random.Random(6)
def vid(): return "".join(rng.choice(ALPHABET) for _ in range(11))

# ── Repeat
assert "--loop-file=inf" in t.mpv_launch_args("/s", 80, False, loop=True)
assert "--loop-file=no" in t.mpv_launch_args("/s", 80, False)
from test_engine import FakeMpv
settings = t.Settings(t.SETTINGS_FILE)
cache = t.AudioCache(t.AUDIO_DIR, settings); mpv = FakeMpv()
eng = t.SongEngine(cache, settings, mpv=mpv); states = []; eng.stateChanged.connect(lambda: states.append(1))
eng.set_repeat(True)
assert mpv.last("set_property")[1] == ["set_property", "loop-file", "inf"] and mpv.loop and states
assert t.Settings(t.SETTINGS_FILE).get("repeat_one", False) is True, "remembered"
n = len(mpv.sent); eng.set_repeat(True); assert len(mpv.sent) == n, "no duplicate command"
mpv.emit(event="property-change", name="loop-file", data=False)    # turned off from media keys
assert not eng.repeat_one and not mpv.loop and t.Settings(t.SETTINGS_FILE).get("repeat_one", True) is False
print("1. repeat one song: mpv loops it, it's remembered, media-key changes are followed: ok")

ctx = t.Ctx(); fe = FakeEngine(); ctx.player = t.Player(ctx.library, engine=fe)
wanted = []; ctx.cache.want = lambda v, p, force=False: wanted.append(v)
lib, player = ctx.library, ctx.player
gym = lib.add_category("Gym", "Loud songs")
for i in range(3): lib.add_song(vid(), f"G{i}", [gym.id], duration=200)
win = t.MainWindow(ctx); ctx.window = win; bar = win.transport
t.toggle_category_play(player, gym.id); fe.phaseChanged.emit(player.current, "playing")
assert bar.shuffle_button.isEnabled() and not bar.shuffle_button._active
player.toggle_shuffle(); assert player.mode_in(gym.id) == "shuffle" and bar.shuffle_button._active
player.toggle_repeat(); player.state.emit()
assert fe.repeat_one and bar.repeat_button._active and bar.status._full.endswith(", shuffled, on repeat")
player.toggle_repeat(); player.state.emit(); assert not bar.repeat_button._active
player.play_song(lib.categories[0].song_ids[0], gym.id); player.stop()
player.play_song(gym.song_ids[1], gym.id); fe.phaseChanged.emit(player.current, "playing")
assert player.queue.mode == "single" and not bar.shuffle_button.isEnabled(), "shuffle needs a whole category"
player.toggle_shuffle(); assert player.queue.mode == "single"
player.stop()
print("2. bottom bar: shuffle and repeat toggles, shown in the status line: ok")

# ── Share codes
songs = [(vid(), 120 + i, f"Renamed ✦ {i}" if i % 7 == 0 else "") for i in range(100)]
big = lib.add_category("Road trip 🚗", "Everyone's picks")
for v, d, custom in reversed(songs): lib.add_song(v, custom, [big.id], duration=d)
share = lib.ensure_share_id(big.id); assert share and t.Library(t.LIBRARY_FILE).category(big.id).share_id == share
code = t.make_share_code(lib, big)
batch = t.read_share_code(code)
assert batch.title == "Road trip 🚗" and batch.subtitle == "Everyone's picks" and batch.share_id == share
assert [(e["video_id"], e["duration"], e["custom"]) for e in batch.entries] == songs
print(f"3. share code round trip: 100 songs with renames and lengths → {len(code)} characters: ok")

wrapped = "\n".join(code[i:i + 50] for i in range(0, len(code), 50))
assert t.read_share_code("\n " + wrapped + " \n") is not None and t.read_share_code(code.replace("tapedeck", "TAPEDECK", 1))
def encode(obj): return t.SHARE_PREFIX + base64.urlsafe_b64encode(zlib.compress(json.dumps(obj).encode())).decode().rstrip("=")
bad = {
    "truncated": code[:len(code) // 2], "garbage": t.SHARE_PREFIX + "!!!not*base64",
    "not zlib": t.SHARE_PREFIX + base64.urlsafe_b64encode(b"hello world").decode(),
    "not json": t.SHARE_PREFIX + base64.urlsafe_b64encode(zlib.compress(b"\xff\xfe nope")).decode(),
    "wrong shape": encode([1, 2, 3]), "no songs list": encode({"n": "x"}), "empty": t.SHARE_PREFIX,
    "zip bomb": t.SHARE_PREFIX + base64.urlsafe_b64encode(zlib.compress(b'{"s":[' + b" " * 50_000_000 + b"]}", 9)).decode(),
}
for name, text in bad.items():
    assert t.read_share_code(text) is None, name
odd = t.read_share_code(encode({"n": 5, "i": "../../etc", "s": ["dQw4w9WgXcQ", "bad", ["dQw4w9WgXcQ"], [True], ["aaaaaaaaaaa", True, 7], ["bbbbbbbbbbb", -5]]}))
assert [e["video_id"] for e in odd.entries] == ["dQw4w9WgXcQ", "aaaaaaaaaaa", "bbbbbbbbbbb"] and odd.title == "Shared playlist"
assert odd.share_id == "" and odd.entries[1]["duration"] is None and odd.entries[1]["custom"] == "" and odd.entries[2]["duration"] is None
many = t.read_share_code(encode({"s": [vid() for _ in range(t.MAX_SHARED_SONGS + 50)]}))
assert len(many.entries) == t.MAX_SHARED_SONGS
print("4. damaged, oversized and malicious codes are refused or cleaned up (zip bomb included): ok")

ids = [vid() for _ in range(3)]
pasted = f"https://youtu.be/{ids[0]}\n  https://www.youtube.com/watch?v={ids[1]}&list=PLxyz, nonsense; youtu.be/{ids[0]}\tyoutube.com/shorts/{ids[2]}"
assert t.parse_link_list(pasted) == ids
assert t.song_links(lib, big).splitlines()[0] == t.watch_url(songs[0][0])
print("5. lists of links: any separators, duplicates dropped, order kept: ok")

# ── Importing a share code, then a newer one: "update to match"
class Clipboard:
    text = ""
    def setText(self, text): Clipboard.text = text
t.QApplication.clipboard = staticmethod(lambda: Clipboard())
win.open_share(big.id)
sheet = win._overlay.card
assert isinstance(sheet, t.ShareSheet) and sheet.code == code and sheet.code_box.toPlainText() != "x"
sheet.on_primary(); assert Clipboard.text == code and win._overlay is None and win.toast.text() == "Share code copied"
win.open_share(big.id); win._overlay.card.on_secondary()
assert Clipboard.text.splitlines() == [t.watch_url(v) for v, _, _ in songs] and win.toast.text() == "Links copied"
empty = lib.add_category("Empty"); win.open_share(empty.id); assert win._overlay is None, "nothing to share"
print("6. Share: copies the code or the links and says so; empty categories can't be shared: ok")

from pathlib import Path
mine_paths = (t.LIBRARY_FILE, t.SETTINGS_FILE, t.AUDIO_DIR)
t.LIBRARY_FILE, t.SETTINGS_FILE, t.AUDIO_DIR = (Path(base) / "friend" / name for name in ("library.json", "settings.json", "audio"))
friend = t.Ctx(); friend.player = t.Player(friend.library, engine=FakeEngine())   # a different person's library
t.LIBRARY_FILE, t.SETTINGS_FILE, t.AUDIO_DIR = mine_paths
assert not friend.library.categories
friend.cache.want = lambda *a, **k: None
asked = []; friend.fetcher.request = lambda v, need_duration=True: asked.append((v, need_duration))
fwin = t.MainWindow(friend); friend.window = fwin
fwin.open_import_playlist(); imp = fwin._overlay.card
imp._link_changed(code)
assert imp.result.kind == "code" and imp.match is None and imp.preview.title.full_text == "Road trip 🚗"
assert imp.preview.channel.full_text == "100 songs, 4 h 42 min, from a Tapedeck share code", imp.preview.channel.full_text
imp.on_primary()
assert imp.update_check.isHidden() and imp.new_check.isChecked() and imp.name_input.text() == "Road trip 🚗"
imp.on_primary()
mine = friend.library.categories[0]
assert mine.title == "Road trip 🚗" and mine.subtitle == "Everyone's picks" and mine.share_id == share
assert [friend.library.song(s).video_id for s in mine.song_ids] == [v for v, _, _ in songs]
first = friend.library.song(mine.song_ids[0])
assert first.title == "Renamed ✦ 0" and first.duration == 120 and first.display_title == "Renamed ✦ 0"
assert asked and all(need is False for _, need in asked), "titles only: lengths came in the code"
assert fwin.current_page == mine.id and fwin.toast.text() == "Imported 100 songs into “Road trip 🚗”."
print("7. a friend imports the code: same name, subtitle, order, renames and lengths; only titles looked up: ok")

lib.remove_song(big.id, big.song_ids[0]); lib.remove_song(big.id, big.song_ids[5])
extra = lib.add_song(vid(), "Brand new", [big.id], duration=99)
lib.move_song(big.id, big.song_ids[-1], 1)
lib.rename_category(big.id, title="Road trip 2026")
newer = t.make_share_code(lib, big)
fwin.open_import_playlist(); imp = fwin._overlay.card
imp._link_changed(newer)
assert imp.match is mine and "Your “Road trip 🚗”, shared back: 1 new, 2 removed" == imp.preview.channel.full_text
imp.on_primary()
assert not imp.update_check.isHidden() and imp.update_check.isChecked() and imp.updating
assert not imp.picker.isEnabled() and not imp.new_check.isEnabled() and imp.primary.text() == "Update “Road trip 🚗”"
imp.update_check.setChecked(False); imp._validate()
assert imp.picker.isEnabled() and imp.new_check.isEnabled() and imp.primary.text().startswith("Import")
imp.update_check.setChecked(True); imp._validate(); imp.on_primary()
assert [friend.library.song(s).video_id for s in mine.song_ids] == [friend.library.song(s).video_id for s in mine.song_ids]
assert [friend.library.song(s).video_id for s in mine.song_ids] == [lib.song(s).video_id for s in big.song_ids], "matches exactly"
assert mine.title == "Road trip 2026" and fwin.sidebar.tabs[mine.id]._text == "Road trip 2026"
assert fwin.toast.text() == "Updated “Road trip 2026”: added 1 song and removed 2 songs.", fwin.toast.text()
fwin.open_import_playlist(); imp = fwin._overlay.card; imp._link_changed(newer); imp.on_primary(); imp.on_primary()
assert fwin.toast.text() == "“Road trip 2026” already matched."
print("8. a newer code updates the friend's copy: adds, removes, reorders and renames to match: ok")

# Sending it back the other way works too: the friend's copy keeps the same share id
back = t.make_share_code(friend.library, mine)
assert t.read_share_code(back).share_id == share
win.open_import_playlist(); imp = win._overlay.card; imp._link_changed(back)
assert imp.match is big
win._overlay.dismiss()
print("9. codes sent back are recognized too, so two people can keep a playlist in step: ok")

# ── Pasted links and problems
fwin.show_page("")   # from the overview, "New category" is the default (on a page, that page's category is)
fwin.open_import_playlist(); imp = fwin._overlay.card
links = "\n".join(t.watch_url(v) for v, _, _ in songs[:4])
imp._link_changed(links)
assert imp.result.kind == "links" and imp.preview.title.full_text == "Imported songs"
assert imp.preview.channel.full_text == "4 songs, from pasted links"
imp._link_changed(code[:60]); assert imp.link_hint.text() == t.BROKEN_CODE_HINT and imp.result is None
imp._link_changed("https://youtu.be/" + songs[0][0]); assert imp.link_hint.text() == t.SINGLE_VIDEO_HINT
imp._link_changed("my favourite songs"); assert imp.link_hint.text() == t.NOT_IMPORTABLE_HINT
imp._link_changed(links); imp.on_primary(); imp.on_primary()
assert any(c.title == "Imported songs" and len(c.song_ids) == 4 for c in friend.library.categories)
print("10. pasted links import too; broken codes and single links explain themselves: ok")

# ── Song details: titles alone don't need yt-dlp
mf = t.MetaFetcher(); mf.has_ytdlp = True
n = len(FakeProcess.all); t.QProcess = FakeProcess
mf.request("dQw4w9WgXcQ", need_duration=False)
assert len(FakeProcess.all) == n, "title only: no yt-dlp run"
print("11. a title-only lookup skips yt-dlp: ok")

# ── Accent color
for text, expected in (("#4592a2", "#4592a2"), ("4592A2", "#4592a2"), (" #49a ", "#4499aa"), ("#12345", None),
                       ("#gggggg", None), ("", None), ("red", None)):
    assert t.parse_hex(text) == expected, text
assert round(t.contrast(t.BLACK, t.WHITE)) == 21 and t.contrast("#4592a2", "#4592a2") == 1
default = t.accent_palette(t.DEFAULT_ACCENT)
assert default == {"ACCENT": "#4592a2", "ACCENT_HI": "#56a7b8", "ACCENT_LO": "#387985", "ACCENT_WASH": "#0c1a1d",
                   "ACCENT_DIM_BG": "#17292d", "ACCENT_DIM_FG": "#4f6c72", "ON_ACCENT": t.BLACK}, "the default looks exactly as before"
assert t.accent_palette("#ffd400")["ON_ACCENT"] == t.BLACK and t.accent_palette("#1a237e")["ON_ACCENT"] == t.WHITE
pink = t.accent_palette("#e2609b")
assert t.luminance(pink["ACCENT_HI"]) > t.luminance("#e2609b") > t.luminance(pink["ACCENT_LO"]) > t.luminance(pink["ACCENT_WASH"])
print("12. accent palettes: the default is unchanged; text on the accent picks black or white for contrast: ok")

t.set_accent("#1a237e")
css = t.build_stylesheet()
assert "QPushButton#Primary { background: #1a237e; color: #ffffff;" in css and "#4592a2" not in css
t.set_accent("not a color"); assert t.ACCENT == t.DEFAULT_ACCENT, "nonsense falls back to the default"
print("13. the stylesheet follows the accent; bad values fall back to the default: ok")

win.open_settings(); st = win._overlay.card
assert isinstance(st, t.SettingsSheet) and st.hex_input.text() == "#4592a2" and st.swatches[0]._selected
st.hex_input.setText("#12"); st._hex_changed("#12")
assert not st.primary.isEnabled() and st.accent_hint.property("error") is True and st.preview.color is None
st.hex_input.setText("#202020"); st._hex_changed("#202020")
assert st.primary.isEnabled() and "hard to see" in st.accent_hint.text(), "warns, but allows it"
st.hex_input.setText("e2609b"); st._hex_changed("e2609b")
assert st.primary.isEnabled() and st.preview.color == "#e2609b" and [s._selected for s in st.swatches].count(True) == 1
assert st.save_check.isChecked() == ctx.cache.enabled
got = []; st.submitted.connect(lambda choice: got.append((choice["accent"], choice["saving"]))); st.save_check.setChecked(False); st.on_primary()
assert got == [("#e2609b", False)] and win._overlay is None and not ctx.cache.enabled, "saving switched off"
old_root = win.root
win.apply_accent("#e2609b")                        # what Save schedules once its click has finished
assert t.ACCENT == "#e2609b" and t.Settings(t.SETTINGS_FILE).get("accent", "") == "#e2609b"
assert win.root is not old_root and win.toast.text() == "Accent color updated", "rebuilt in the new color"
assert win.sidebar.settings_button is not None
t.set_accent(t.Settings(t.SETTINGS_FILE).get("accent", t.DEFAULT_ACCENT)); assert t.ACCENT == "#e2609b", "used on next start"
t.set_accent(t.DEFAULT_ACCENT)
print("14. Settings: type or pick a color, live preview, low-contrast warning, applied app-wide and remembered: ok")
