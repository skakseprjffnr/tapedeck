"""A line-for-line Python port of ChunkedDataSource, run against a simulated YouTube server."""
import os, random
UNSET, END, PIECE = -1, -1, 8 << 20

class RangeError(IOError):
    response_code = 416

class FakeServer:
    """Serves byte ranges like googlevideo: 206 with Content-Range; can cut a response short."""
    def __init__(self, data, give_total=True, cut_after=None):
        self.data, self.give_total, self.cut_after = data, give_total, cut_after
        self.requests = []
    def source(self): return FakeHttp(self)

class FakeHttp:
    def __init__(self, server): self.server, self.open_ = server, False
    def open(self, position, length):
        s = self.server
        s.requests.append((position, length))
        end = len(s.data) if length == UNSET else min(len(s.data), position + length)
        if position >= len(s.data): raise RangeError()
        self.body = s.data[position:end]
        if s.cut_after is not None and len(s.requests) == s.cut_after:
            self.body = self.body[: len(self.body) // 2]  # the connection drops midway
            self.reported = end - position                # but the header promised the full piece
        else:
            self.reported = len(self.body)
        self.headers = {"Content-Range": [f"bytes {position}-{end - 1}/{len(s.data)}"]} if s.give_total else {}
        self.at, self.open_ = 0, True
        return self.reported
    def read(self, n):
        if self.at >= len(self.body): return END, b""
        chunk = self.body[self.at:self.at + n]; self.at += len(chunk); return len(chunk), chunk
    def close(self): self.open_ = False

class Chunked:  # mirrors Chunked.kt
    def __init__(self, upstream): self.up = upstream; self.opened = False
    def open(self, position, length, clen=None):
        self.opened = True
        self.base = position; self.next = position
        self.stop = position + length if length != UNSET else UNSET
        if clen is not None and clen > 0 and (self.stop == UNSET or self.stop > clen): self.stop = clen
        if self.stop != UNSET and self.next >= self.stop:
            self.piece_left, self.last_short = 0, True; return 0
        self.open_piece()
        return self.stop - position if self.stop != UNSET else UNSET
    def open_piece(self):
        wanted = min(PIECE, self.stop - self.next) if self.stop != UNSET else PIECE
        try:
            length = self.up.open(self.next, wanted)
        except RangeError:
            if self.stop != UNSET or self.next == self.base: raise
            self.piece_left, self.last_short, self.stop = 0, True, self.next
            return
        self.piece_left = length if length != UNSET else wanted
        self.last_short = self.piece_left < wanted
        if self.stop == UNSET:
            cr = self.up.headers.get("Content-Range")
            if cr: self.stop = int(cr[0].rsplit("/", 1)[1])
    def read(self, n):
        while True:
            if self.stop != UNSET and self.next >= self.stop: return END, b""
            if self.piece_left == 0:
                if self.stop == UNSET and self.last_short: return END, b""
                self.up.close(); self.open_piece()
                if self.piece_left == 0: return END, b""
                continue
            count, chunk = self.up.read(min(n, self.piece_left))
            if count == END:
                if self.stop == UNSET: return END, b""
                raise IOError("YouTube ended the song early")
            self.next += count; self.piece_left -= count
            return count, chunk

def fetch(data, position=0, length=UNSET, clen=True, give_total=True, cut_after=None):
    server = FakeServer(data, give_total, cut_after)
    src = Chunked(server.source())
    reported = src.open(position, length, len(data) if clen else None)
    out = bytearray()
    while True:
        count, chunk = src.read(random.choice([4096, 65536, 131072]))
        if count == END: break
        out += chunk
    return bytes(out), reported, server.requests

random.seed(5)
cases = 0
for size in (1, 300_000, 4_000_000, PIECE - 1, PIECE, PIECE + 1, 30_000_000):
    data = os.urandom(size)
    for clen, give_total in ((True, True), (False, True), (False, False)):
        for position, length in ((0, UNSET), (size // 3, UNSET), (size // 4, max(1, size // 2))):
            got, reported, requests = fetch(data, position, length, clen, give_total)
            expected = data[position:] if length == UNSET else data[position:position + length]
            assert got == expected, (size, clen, give_total, position, length)
            assert all(l != UNSET and l <= PIECE for _, l in requests), "every request is bounded"
            known = clen or give_total or length != UNSET
            want = len(expected) if known else UNSET
            assert reported == want or (not clen and give_total and length == UNSET and reported == len(expected)), (reported, want)
            cases += 1
typical = fetch(os.urandom(4_000_000))[2]
assert typical == [(0, 4_000_000)], typical
mix = fetch(os.urandom(30_000_000))[2]
assert [l for _, l in mix] == [PIECE, PIECE, PIECE, 30_000_000 - 3 * PIECE]
try:
    fetch(os.urandom(20_000_000), cut_after=2); raise AssertionError("should notice the cut")
except IOError as e:
    assert "early" in str(e)
print(f"{cases} reads byte-identical; every request bounded at 8 MiB or less")
print(f"a typical 4 MB song is one request {typical}; a 30 MB mix is {len(mix)} pieces")
print("a server that cuts a piece short is reported as an error, not saved as a shorter song")
