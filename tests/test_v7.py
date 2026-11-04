import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import base64, json, os, sys, tempfile, time, zlib
from pathlib import Path
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
from test_queue import FakeEngine
print("---- v0.7 ----")

# ── Runtime
S = lambda d: t.Song(id=t.new_id(), video_id="dQw4w9WgXcQ", duration=d)
assert t.runtime_text([S(200), S(190), S(230)]) == "10 min"
assert t.runtime_text([S(200), S(None), S(230)]) == "at least 7 min"
assert t.runtime_text([S(30)]) == "" and t.runtime_text([S(3600), S(780)]) == "1 h 13 min"
ctx = t.Ctx(); ctx.player = t.Player(ctx.library, engine=FakeEngine()); ctx.cache.want = lambda *a, **k: None
lib = ctx.library
gym = lib.add_category("Gym")
songs = [lib.add_song(f"g{i:010d}", f"G{i}", [gym.id], duration=200) for i in range(3)]
late = lib.add_song("lateeeeeeee", "Late", [gym.id])
win = t.MainWindow(ctx); ctx.window = win
card = win.cards[gym.id]
assert card.meta.text() == "4 songs, at least 10 min"
lib.apply_metadata("lateeeeeeee", "Late", "", 400); win._update_home_meta()   # what the 200 ms timer runs
assert card.meta.text() == "4 songs, 17 min", card.meta.text()
assert win.home_meta.text() == "1 category, 4 songs, 17 min"
print("1. every category shows its runtime, 'at least' until all lengths are known: ok")

# ── Copying links
class Clipboard:
    text = ""
    def setText(self, text): Clipboard.text = text
t.QApplication.clipboard = staticmethod(lambda: Clipboard())
t.copy_text(ctx, t.watch_url("dQw4w9WgXcQ"), "YouTube link copied")
assert Clipboard.text == "https://www.youtube.com/watch?v=dQw4w9WgXcQ" and win.toast.text() == "YouTube link copied"
t.copy_text(ctx, t.music_url("dQw4w9WgXcQ"), "YouTube Music link copied")
assert Clipboard.text == "https://music.youtube.com/watch?v=dQw4w9WgXcQ"
print("2. right-click a song: copy its YouTube or YouTube Music link: ok")

# ── Library codes
chill = lib.add_category("Chill", "Slow ones")
lib.add_song("cccccccccc0", "", [chill.id], yt_title="Calm", channel="Band C", duration=300)
for c in lib.categories: lib.ensure_share_id(c.id)
code = t.make_library_code(lib)
assert code.startswith(t.LIBRARY_PREFIX) and t.looks_like_library_code(code) and not t.looks_like_share_code(code)
payload = json.loads(zlib.decompress(base64.urlsafe_b64decode(code[len(t.LIBRARY_PREFIX):] + "==")))
assert payload["a"] == t.ACCENT, "the phone gets the accent too"
batches = t.read_library_code(code)
assert [b.title for b in batches] == ["Gym", "Chill"] and batches[1].subtitle == "Slow ones"
assert batches[1].entries == [{"video_id": "cccccccccc0", "duration": 300, "title": "Calm", "custom": "", "channel": "Band C"}]
assert batches[0].share_id == gym.share_id and len(batches[0].entries) == 4
assert t.read_library_code(code[:40]) is None and t.read_share_code(code) is None
print("3. library code: every category with titles, channels, lengths and share ids, plus the accent: ok")

other_ctx_paths = (t.LIBRARY_FILE, t.SETTINGS_FILE, t.AUDIO_DIR)
t.LIBRARY_FILE, t.SETTINGS_FILE, t.AUDIO_DIR = (Path(base) / "pc2" / n for n in ("library.json", "settings.json", "audio"))
pc2 = t.Ctx(); pc2.player = t.Player(pc2.library, engine=FakeEngine()); pc2.cache.want = lambda *a, **k: None
pc2.fetcher.request = lambda *a, **k: None
t.LIBRARY_FILE, t.SETTINGS_FILE, t.AUDIO_DIR = other_ctx_paths
w2 = t.MainWindow(pc2); pc2.window = w2
w2.open_import_playlist(); imp = w2._overlay.card
imp._link_changed(code)
assert imp.is_library and imp.preview.channel.full_text == "2 categories, 5 songs"
imp.on_primary(); assert imp.primary.text() == "Import 2 categories" and imp.library_note.isVisible() and imp.picker.isHidden()
imp.on_primary()
assert [c.title for c in pc2.library.categories] == ["Gym", "Chill"] and w2.toast.text() == "Library imported: added 2 categories."
assert pc2.library.song(pc2.library.categories[1].song_ids[0]).display_title == "Calm"
lib.add_song("newnewnewne", "Fresh", [gym.id], duration=100)
w2.open_import_playlist(); imp = w2._overlay.card; imp._link_changed(t.make_library_code(lib))
assert "2 already here will be updated" in imp.preview.channel.full_text
imp.on_primary(); imp.on_primary()
assert len(pc2.library.categories) == 2 and len(pc2.library.categories[0].song_ids) == 5
assert w2.toast.text() == "Library imported: updated 2."
print("4. a whole library imports on another computer, and later codes update it: ok")

# ── The transfer server's HTTP handling (more in test_v8)
from test_v8_helpers import FakeSocket, connection_for
transfer = t.PhoneTransfer("tapedeck:lib:1:abc")
sent = []; transfer.sent.connect(lambda: sent.append(1))
ok = FakeSocket(f"GET /t/{transfer.token} HTTP/1.1\r\nHost: x\r\n\r\n".encode()); transfer._read(connection_for(ok))
assert ok.written.startswith(b"HTTP/1.1 200 OK\r\n") and ok.written.endswith(b"\r\n\r\ntapedeck:lib:1:abc") and ok.closed and sent
wrong = FakeSocket(b"GET /t/guess HTTP/1.1\r\n\r\n"); transfer._read(connection_for(wrong))
assert wrong.written.startswith(b"HTTP/1.1 404") and b"tapedeck" not in wrong.written and len(sent) == 1
part = FakeSocket(f"GET /t/{transfer.token} HT".encode()); transfer._read(connection_for(part))
assert part.written == b"", "waits for the whole request"
head = FakeSocket(f"HEAD /t/{transfer.token} HTTP/1.1\r\n\r\n".encode()); transfer._read(connection_for(head))
assert head.written.endswith(b"\r\n\r\n") and len(sent) == 1, "HEAD gets headers only and doesn't count"
print("5. transfer server: only the one-time address gets the library; everything else is 404: ok")

win.open_phone(); phone = win._overlay.card
assert isinstance(phone, t.PhoneSheet) and phone.code.startswith(t.LIBRARY_PREFIX)
phone.on_secondary(); assert Clipboard.text == phone.code and "Paste it into Import" in win.toast.text()
phone.transfer.url = "http://192.168.1.5:5000/t/x"; phone.qr.set_text(phone.transfer.url)
assert len(phone.qr.matrix) in (29, 33), "a short link makes a small, easy QR code"
win._overlay.dismiss()
print("6. Copy to your phone: a QR for the Wi-Fi link, and the code to paste as a fallback: ok")

# ── Lighter on memory, disk and CPU
thumbs = t.ThumbCache(Path(base) / "thumbs")
for i in range(300): thumbs._remember(f"v{i:010d}", t.QPixmap())
assert len(thumbs._memory) == t.ThumbCache.MEMORY_LIMIT and "v0000000299" in thumbs._memory and "v0000000000" not in thumbs._memory
thumbs._failed["xxxxxxxxxxx"] = time.monotonic() + 60
assert thumbs.get("xxxxxxxxxxx") is None and "xxxxxxxxxxx" not in thumbs._pending, "waits before retrying"
thumbs._failed["xxxxxxxxxxx"] = time.monotonic() - 1; thumbs.get("xxxxxxxxxxx")
assert "xxxxxxxxxxx" in thumbs._pending, "then tries again"
print("7. thumbnails: at most 240 kept in memory (oldest dropped); failed ones retried later: ok")

before = t.LIBRARY_FILE.read_text()
lib.apply_metadata(songs[0].video_id, "Renamed by YouTube", "Chan", 201)
assert t.LIBRARY_FILE.read_text() == before, "details arriving don't each rewrite the file"
lib.flush()
assert "Renamed by YouTube" in t.LIBRARY_FILE.read_text(), "…but they're written soon (and on quit)"
print("8. song details are written in batches, and flushed on quit: ok")

from test_engine import FakeMpv
fake_now = [100.0]; real_monotonic = time.monotonic; t.time.monotonic = lambda: fake_now[0]
eng = t.SongEngine(ctx.cache, ctx.settings, mpv=FakeMpv())
reports = []; eng.positionChanged.connect(lambda p, d: reports.append(p))
eng.song = songs[0]; eng._stage = "playing"
for i in range(100):  # mpv: 100 updates over 2 seconds
    fake_now[0] += 0.02
    eng._property("time-pos", 10 + i * 0.02)
assert 6 <= len(reports) <= 10, len(reports)
n = len(reports); fake_now[0] += 0.01; eng._property("time-pos", 95.0)
assert len(reports) == n + 1, "a seek shows straight away"
t.time.monotonic = real_monotonic
print(f"9. position: {len(reports) - 1} screen updates for 100 mpv reports; seeks still instant: ok")

class Mods:
    def __init__(self, ctrl): self.ctrl = ctrl
    def __and__(self, other): return self.ctrl
class Delta:
    def __init__(self, y): self._y = y
    def y(self): return self._y
class Wheel:
    def __init__(self, y, ctrl=True): self._d, self._m, self.accepted = Delta(y), Mods(ctrl), None
    def modifiers(self): return self._m
    def angleDelta(self): return self._d
    def accept(self): self.accepted = True
    def ignore(self): self.accepted = False
root = t.Root(); notches = []; root.zoomed.connect(notches.append)
root.wheelEvent(Wheel(60)); root.wheelEvent(Wheel(60)); root.wheelEvent(Wheel(-240))
assert notches == [1, -2], notches
slider = t.VolumeSlider(); value = slider.value; e = Wheel(120); slider.wheelEvent(e)
assert slider.value == value and e.accepted is False, "Ctrl+scroll over the volume zooms instead"
e = Wheel(120, ctrl=False); slider.wheelEvent(e); assert slider.value == value + 5
print("10. Ctrl+scroll handled where it happens (no app-wide event hook); volume still scrolls: ok")

big = lib.add_category("Big")
for i in range(50): lib.add_song(f"b{i:010d}", f"B{i}", [big.id], duration=100)
bcard = win.cards[big.id]
assert len(bcard.list.rows) == t.CARD_ROWS and not bcard.see_all.isHidden() and bcard.see_all.text() == "See all 50 songs"
order = list(big.song_ids); shown = order[:t.CARD_ROWS]
bcard.list.reordered.emit([shown[-1]] + shown[:-1])
assert big.song_ids == [shown[-1]] + shown[:-1] + order[t.CARD_ROWS:], "the hidden songs keep their place"
win.show_page(big.id); assert len(win.pages[big.id].list.rows) == 50, "the page has every song"
print("11. cards preview 40 songs with See all; reordering keeps the rest; pages show everything: ok")
