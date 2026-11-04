import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, sys, tempfile, time
from pathlib import Path
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
from test_v8_helpers import FakeSocket, connection_for
print("---- v0.9: songs from the computer ----")

folder = Path(base) / "audio"; folder.mkdir()
song_a = folder / "aaaaaaaaaaa.webm"; song_a.write_bytes(os.urandom(1_000_000))
song_b = folder / "bbbbbbbbbbb.m4a"; song_b.write_bytes(os.urandom(300_000))
transfer = t.PhoneTransfer("tapedeck:lib:1:abc", {"aaaaaaaaaaa": song_a, "bbbbbbbbbbb": song_b})
tok = transfer.token
changes = []; transfer.progressed.connect(lambda: changes.append(1))

def request(text, body=b"", limit=None):
    sock = FakeSocket(text.encode() + body, buffer_limit=limit)
    conn = connection_for(sock); transfer._read(conn)
    return sock, conn
def split(raw):
    head, _, body = raw.partition(b"\r\n\r\n")
    return head.decode(), body

# The phone sends the songs it needs; the computer offers the ones it has saved
need = b"aaaaaaaaaaa\nccccccccccc\nbbbbbbbbbbb\n"
sock, _ = request(f"POST /s/{tok} HTTP/1.1\r\nContent-Length: {len(need)}\r\n\r\n", need)
head, body = split(sock.written)
assert head.startswith("HTTP/1.1 200") and body == b"aaaaaaaaaaa\nbbbbbbbbbbb"
assert transfer.wanted == {"aaaaaaaaaaa", "bbbbbbbbbbb"} and changes
sock, _ = request(f"POST /s/{tok} HTTP/1.1\r\nContent-Length: 50\r\n\r\n", b"aaaaaaaaaaa")
assert sock.written == b"", "waits for the whole list"
sock, _ = request(f"POST /s/{tok} HTTP/1.1\r\nContent-Length: 99999999\r\n\r\n")
assert sock.written.startswith(b"HTTP/1.1 413")
print("1. the phone lists what it needs; the computer offers what it has saved: ok")

# A whole song, fed a chunk at a time to a slow phone
sock, conn = request(f"GET /a/{tok}/aaaaaaaaaaa HTTP/1.1\r\n\r\n", limit=True)
rounds = 1
while conn.handle is not None:
    queued = sock.pending
    assert queued <= 2 * t.PhoneTransfer.CHUNK + 400, "never more than about two chunks waiting"
    sock.drain(); transfer._pump(conn); rounds += 1
head, body = split(sock.written)
assert head.startswith("HTTP/1.1 200 OK") and "Content-Type: audio/webm" in head and "Content-Length: 1000000" in head
assert body == song_a.read_bytes() and sock.closed and "aaaaaaaaaaa" in transfer.done
assert conn.timer.starts >= rounds, "activity keeps the connection from timing out"
print(f"2. a 1 MB song arrives intact in {rounds} rounds of at most two 256 KB chunks: ok")

sock, conn = request(f"GET /a/{tok}/bbbbbbbbbbb HTTP/1.1\r\nRange: bytes=100000-\r\n\r\n")
head, body = split(sock.written)
assert head.startswith("HTTP/1.1 206") and "Content-Range: bytes 100000-299999/300000" in head
assert body == song_b.read_bytes()[100000:] and "Content-Type: audio/mp4" in head and "bbbbbbbbbbb" in transfer.done
transfer.done.discard("bbbbbbbbbbb")
sock, _ = request(f"GET /a/{tok}/bbbbbbbbbbb HTTP/1.1\r\nRange: bytes=0-99\r\n\r\n")
head, body = split(sock.written)
assert "Content-Range: bytes 0-99/300000" in head and body == song_b.read_bytes()[:100]
assert "bbbbbbbbbbb" not in transfer.done, "a piece from the middle isn't the whole song"
sock, _ = request(f"GET /a/{tok}/bbbbbbbbbbb HTTP/1.1\r\nRange: bytes=-500\r\n\r\n")
assert split(sock.written)[1] == song_b.read_bytes()[-500:]
sock, _ = request(f"GET /a/{tok}/bbbbbbbbbbb HTTP/1.1\r\nRange: bytes=400000-\r\n\r\n")
assert sock.written.startswith(b"HTTP/1.1 416") and b"bytes */300000" in sock.written
print("3. resuming partway (from a byte, a slice, the last N bytes) and impossible ranges: ok")

sock, _ = request(f"HEAD /a/{tok}/aaaaaaaaaaa HTTP/1.1\r\n\r\n")
head, body = split(sock.written)
assert "Content-Length: 1000000" in head and body == b"" and sock.closed
for path in (f"/a/{tok}/ccccccccccc", f"/a/{tok}/../../etc/x", f"/a/guess/aaaaaaaaaaa", f"/s/{tok}"):
    sock, _ = request(f"GET {path} HTTP/1.1\r\n\r\n")
    assert sock.written.startswith(b"HTTP/1.1 404"), path
print("4. HEAD answers the phone's 'still there?' check; unknown songs, paths and tokens get 404: ok")

clock = [1000.0]; real = time.monotonic; t.time.monotonic = lambda: clock[0]
speedy = t.PhoneTransfer("x", {"aaaaaaaaaaa": song_a})
sock = FakeSocket(f"GET /a/{speedy.token}/aaaaaaaaaaa HTTP/1.1\r\n\r\n".encode(), buffer_limit=True)
conn = connection_for(sock); speedy._read(conn)
while conn.handle is not None:
    clock[0] += 0.1; sock.drain(); speedy._pump(conn)
rate = speedy.speed
assert 1.5e6 < rate < 3.5e6, rate
clock[0] += 5; assert speedy.speed == 0.0, "idle means 0"
t.time.monotonic = real
print(f"5. sending speed measured over the last few seconds ({rate / 1048576:.1f} MB/s here), 0 when idle: ok")

open_sock, _ = request(f"GET /a/{tok}/aaaaaaaaaaa HTTP/1.1\r\n\r\n", limit=True)
transfer._connections[open_sock] = _
transfer.close()
assert open_sock.aborted, "closing the prompt ends transfers in progress"
print("6. closing the prompt stops the server and any songs still sending: ok")

# The prompt's status line
sys.path.insert(0, HERE)
from test_queue import FakeEngine
ctx = t.Ctx(); ctx.player = t.Player(ctx.library, engine=FakeEngine()); ctx.cache.want = lambda *a, **k: None
lib = ctx.library; cat = lib.add_category("Gym")
lib.add_song("aaaaaaaaaaa", "A", [cat.id]); lib.add_song("bbbbbbbbbbb", "B", [cat.id]); lib.add_song("ddddddddddd", "D", [cat.id])
ctx.cache.files["aaaaaaaaaaa"] = song_a; ctx.cache.files["bbbbbbbbbbb"] = song_b
win = t.MainWindow(ctx); ctx.window = win
win.open_phone(); sheet = win._overlay.card
assert set(sheet.transfer.songs) == {"aaaaaaaaaaa", "bbbbbbbbbbb"}, "only songs saved on this computer are offered"
sheet._sent(); assert sheet.status.text() == "Sent. The library is on your phone now."
sheet.transfer.wanted = {"aaaaaaaaaaa", "bbbbbbbbbbb"}; sheet._show_progress()
assert sheet.status.text().startswith("Sending songs to your phone: 0 of 2") and "Keep this open" in sheet.status.text()
sheet.transfer.done = {"aaaaaaaaaaa", "bbbbbbbbbbb"}; sheet._show_progress()
assert sheet.status.text() == "All 2 songs sent. You can close this."
win._overlay.dismiss()
print("7. the prompt says what's coming from here, counts songs sent, and says when it's safe to close: ok")

# The prompt's layout: nothing long squeezed beside the QR code (the overlapping-text bug)
recorded = []
real_wrapped = t.wrapped_label
def recording(text, name, font, width, lines=0):
    recorded.append((text, width, lines)); return real_wrapped(text, name, font, width, lines)
t.wrapped_label = recording
win.open_phone(); sheet = win._overlay.card
t.wrapped_label = real_wrapped
inner = t.z(460) - 2 * t.z(26); beside_width = inner - t.z(200) - t.z(18)
beside = [r for r in recorded if r[1] == beside_width]
full = [r for r in recorded if r[1] == inner]
assert [r[0][:2] for r in beside] == ["1.", "2."] and all(len(r[0]) <= 80 for r in beside), beside
assert any("come straight from" in r[0] and "2 songs" in r[0] for r in full), full
assert any(r[2] == 2 for r in full), "the status line keeps room for two lines"
win._overlay.dismiss()
print("8. beside the QR code only the two short steps; the explanation and status run full width: ok")

class FakeLabel:
    def __init__(self): self.minimum, self.wrap = None, False
    def setWordWrap(self, on): self.wrap = on
    def heightForWidth(self, width): return 7200 // width  # narrower → taller, like real text
    def setMinimumHeight(self, height): self.minimum = height
class FakeMetrics:
    def __init__(self, font): pass
    def lineSpacing(self): return 18
saved_plain, saved_metrics = t.plain_label, t.QFontMetrics
t.plain_label = lambda text, name, font: FakeLabel(); t.QFontMetrics = FakeMetrics
narrow, wide, reserved = t.wrapped_label("x", "n", None, 190), t.wrapped_label("x", "n", None, 408), t.wrapped_label("", "n", None, 408, lines=2)
t.plain_label, t.QFontMetrics = saved_plain, saved_metrics
assert narrow.wrap and narrow.minimum == 7200 // 190 and wide.minimum == 7200 // 408 and narrow.minimum > wide.minimum
assert reserved.minimum == 36, "two lines reserved even before there's text"
print("9. wrapped text gets the height it needs at its real width, so lines can't overlap: ok")
