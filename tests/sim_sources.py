"""A port of the phone's source rules (resolve, startOver, the failure listener, switching)."""
class StartOver(IOError): pass
class FormatGone(IOError): pass

class Phone:
    def __init__(self):
        self.origins, self.starting_over, self.restarts = {}, set(), {}
        self.from_computer, self.computer_failed = set(), set()
        self.computer = None            # set of songs the PC offers, or None
        self.youtube_formats = {}       # song → list of itags YouTube offers
        self.stored = {}                # song → (origin, bytes stored)
        self.queue = []                 # songs waiting to (re)start
    # mirrors Offline.computerLink (reachability folded into self.computer)
    def computer_link(self, vid):
        if self.computer is None or vid not in self.computer or vid in self.computer_failed: return None
        self.from_computer.add(vid); return f"pc/{vid}"
    def start_over(self, vid):
        self.from_computer.discard(vid); self.starting_over.add(vid); raise StartOver(vid)
    def audio_url(self, vid, itag=None):
        offered = self.youtube_formats.get(vid, ["251"])
        if itag is not None:
            if itag not in offered: raise FormatGone(vid)
            return f"yt/{vid}?itag={itag}"
        return f"yt/{vid}?itag={offered[0]}"
    # mirrors Offline.resolve
    def resolve(self, vid, position):
        resuming = position > 0
        before = self.origins.get(vid) if resuming else None
        if resuming and before is None: self.start_over(vid)
        if before is None or before == "pc":
            link = self.computer_link(vid)
            if link is not None:
                if not resuming: self.origins[vid] = "pc"
                return link
            if before == "pc": self.start_over(vid)
        try:
            url = self.audio_url(vid, before[3:] if before else None)
        except FormatGone:
            self.start_over(vid)
        if not resuming: self.origins[vid] = "yt:" + url.rsplit("=", 1)[1]
        return url
    # mirrors the listener's FAILED / COMPLETED handling and saveAgainFromStart
    def failed(self, vid):
        switching = vid in self.starting_over; self.starting_over.discard(vid)
        computer_quit = vid in self.from_computer; self.from_computer.discard(vid)
        if computer_quit and not switching: self.computer_failed.add(vid)
        if switching or computer_quit:
            self.restarts[vid] = self.restarts.get(vid, 0) + 1
            if self.restarts[vid] > 3: return "gave up"
            self.origins.pop(vid, None); self.stored.pop(vid, None); self.queue.append(vid)
            return "restarting"
        return "failed"
    def completed(self, vid):
        self.from_computer.discard(vid); self.restarts.pop(vid, None); self.origins.pop(vid, None)
    def switch_to_computer(self, in_flight):
        for vid in in_flight:
            if vid in self.computer and (self.origins.get(vid) or "").startswith("yt:"):
                self.restarts.pop(vid, None); self.origins.pop(vid, None); self.stored.pop(vid, None); self.queue.append(vid)
    # one download attempt: resolve from where the store leaves off, fetch some or all of it
    def attempt(self, vid, finish=True, fail_midway=False):
        position = self.stored.get(vid, (None, 0))[1]
        try:
            url = self.resolve(vid, position)
        except StartOver:
            return self.failed(vid)
        origin = "pc" if url.startswith("pc/") else "yt:" + url.rsplit("=", 1)[1]
        held = self.stored.get(vid, (origin, 0))[0]
        assert held == origin, f"MIXED SOURCES for {vid}: stored {held}, continuing from {origin}"
        if fail_midway:
            self.stored[vid] = (origin, 1000)
            return self.failed(vid)
        self.stored[vid] = (origin, 4000 if finish else 1000)
        if finish: self.completed(vid); return "saved from " + origin
        return "partly saved from " + origin

p = Phone(); p.computer = {"a", "b", "c"}
assert p.attempt("a") == "saved from pc"
assert p.attempt("z") == "saved from yt:251", "not on the computer: YouTube"
print("1. new songs: the computer when it has them, otherwise YouTube: ok")

assert p.attempt("b", finish=False) == "partly saved from pc"
assert p.attempt("b") == "saved from pc"
p.youtube_formats["y"] = ["251", "140"]; p.computer = None
assert p.attempt("y", finish=False) == "partly saved from yt:251"
p.youtube_formats["y"] = ["140", "251"]  # YouTube now lists another format first
assert p.attempt("y") == "saved from yt:251", "keeps the format it began in"
print("2. a resumed song continues from the same place, even the same YouTube format: ok")

p.computer = {"c"}
assert p.attempt("c", fail_midway=True) == "restarting", "the computer stopped mid-song"
assert "c" in p.computer_failed and p.queue == ["c"]
p.computer = None; p.queue.clear()
assert p.attempt("c") == "saved from yt:251", "starts over from YouTube instead of mixing"
print("3. the computer goes away mid-song: that song starts over from YouTube, never mixed: ok")

p.youtube_formats["f"] = ["251"]
assert p.attempt("f", finish=False) == "partly saved from yt:251"
p.youtube_formats["f"] = ["140"]
assert p.attempt("f") == "restarting" and p.attempt("f") == "saved from yt:140"
print("4. YouTube drops the format a song began in: it starts over in the new one: ok")

p.stored["old"] = (None, 2000)  # stored by 0.9.0/0.9.1: no record of where from
assert p.attempt("old") == "restarting" and p.attempt("old").startswith("saved from")
print("5. a part stored by an older version (source unknown) starts over once: ok")

p.computer = None
assert p.attempt("s", finish=False) == "partly saved from yt:251"
p.computer = {"s"}; p.queue.clear(); p.switch_to_computer(["s"])
assert p.queue == ["s"] and p.attempt("s") == "saved from pc"
print("6. after a scan, a song partway through from YouTube switches to the computer: ok")

p.computer = {"x"}; p.computer_failed.clear()
results = []
for _ in range(5):
    p.computer_failed.discard("x"); p.from_computer.clear()
    results.append(p.attempt("x", fail_midway=True))
assert results[:3] == ["restarting"] * 3 and results[3] == "gave up", results
print("7. a song that keeps failing stops after 3 fresh starts (Try again can restart it): ok")
