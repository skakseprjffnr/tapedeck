import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import random, sys, tempfile
from pathlib import Path
sys.path.insert(0, ROOT)
import tapedeck as t
t.missing_tools = lambda: ""   # pretend mpv and yt-dlp are installed

class FakeCache:
    def __init__(self): self.wanted = []; self.enabled = True
    def want(self, video_id, priority, force=False): self.wanted.append((video_id, priority))

class FakeEngine(t.QObject):
    phaseChanged = t.Signal(str, str); ended = t.Signal(str); failed = t.Signal(str, str)
    infoResolved = t.Signal(str, object); notice = t.Signal(str); advanced = t.Signal(str)
    positionChanged = t.Signal(object, object); stateChanged = t.Signal()
    def __init__(self):
        super().__init__(); self.calls = []; self.cache = FakeCache(); self.next_song = None
        self.paused = False; self.volume = 80; self.muted = False; self.position = None
        self.duration = None; self.slow_start = False; self.buffering = False; self.song = None
        self.repeat_one = False
    def play(self, song): self.calls.append(("play", song.id)); self.song = song; self.phaseChanged.emit(song.id, "loading")
    def stop(self): self.calls.append(("stop",)); self.song = None
    def set_next(self, song): self.next_song = song; self.calls.append(("next", song.id if song else None))
    def toggle_pause(self): self.paused = not self.paused; self.calls.append(("pause", self.paused))
    def seek(self, seconds): self.calls.append(("seek", seconds))
    def set_volume(self, v): self.volume = v
    def set_muted(self, m): self.muted = m
    def set_repeat(self, on): self.repeat_one = on; self.calls.append(("repeat", on))
    def shutdown(self): self.calls.append(("shutdown",))

def setup(n=5):
    lib = t.Library(Path(tempfile.mkdtemp()) / "library.json")
    cat = lib.add_category("Gym"); other = lib.add_category("Chill")
    songs = [lib.add_song(f"{i:011d}", f"S{i}", [cat.id]) for i in range(n)]
    cat.song_ids = [s.id for s in songs]            # S0..S4 in order
    eng = FakeEngine(); player = t.Player(lib, engine=eng)
    notes = []; player.notice.connect(notes.append)
    return lib, cat, other, songs, eng, player, notes

def title(lib, sid): return (lib.song(sid) or player.current_song).display_title
def play_through(player, eng, lib, limit=50):
    """Let every song start and finish; return the titles in the order played."""
    played = []
    for _ in range(limit):
        if not player.current: break
        sid = player.current; played.append(title(lib, sid))
        eng.phaseChanged.emit(sid, "playing"); eng.ended.emit(sid)
    return played

# 1. In order, start to finish
lib, cat, other, songs, eng, player, notes = setup()
player.play_category(cat.id)
assert player.phase == "loading" and player.mode_in(cat.id) == "order" and player.mode_in(other.id) == ""
assert player.progress() == (1, 5) and player.has_previous() and player.has_next(), "previous restarts the first song"
eng.phaseChanged.emit(player.current, "playing")
assert player.phase == "playing" and eng.next_song is songs[1], "the engine knows what comes next"
assert [v for v, _ in eng.cache.wanted][-2:] == [songs[2].video_id, songs[3].video_id], "the two after that get saved"
eng.ended.emit(player.current)
assert title(lib, player.current) == "S1" and player.progress() == (2, 5)
assert play_through(player, eng, lib) == ["S1", "S2", "S3", "S4"]
assert player.queue is None and player.phase == "idle" and player.current == ""
print("1. in order, start to finish (next song prepared ahead): ok")

# 2. Shuffle plays every song exactly once
random.seed(7)
lib, cat, other, songs, eng, player, notes = setup(8)
player.play_category(cat.id, shuffle=True)
assert player.mode_in(cat.id) == "shuffle"
played = play_through(player, eng, lib)
assert sorted(played) == sorted(s.display_title for s in songs) and len(played) == 8
assert played != [s.display_title for s in songs], "actually shuffled"
print("2. shuffle plays all 8 once, in a new order:", " ".join(played), ": ok")

# 3. Next / previous
lib, cat, other, songs, eng, player, notes = setup()
player.play_category(cat.id); player.next(); player.next()
assert title(lib, player.current) == "S2"
player.previous(); assert title(lib, player.current) == "S1"
player.previous(); assert title(lib, player.current) == "S0"; player.previous()
assert title(lib, player.current) == "S0" and eng.calls[-1] == ("seek", 0.0), "at the start, previous restarts"
player.next(); eng.position = 42.0; player.previous()
assert title(lib, player.current) == "S1" and eng.calls[-1] == ("seek", 0.0), "well into a song, previous restarts it"
eng.position = 1.0; player.previous(); assert title(lib, player.current) == "S0"; eng.position = None
print("3. next / previous: ok")

# 4. Row ▶ during in-order play jumps there and carries on
player.play_song(songs[3].id, cat.id)
assert title(lib, player.current) == "S3" and player.mode_in(cat.id) == "order"
assert play_through(player, eng, lib) == ["S3", "S4"]
print("4. row ▶ jumps within the playing category: ok")

# 5. Row ▶ during shuffle: that song next, rest of the shuffle kept
random.seed(3)
lib, cat, other, songs, eng, player, notes = setup(6)
player.play_category(cat.id, shuffle=True)
first = player.current; eng.phaseChanged.emit(first, "playing")
upcoming = [s for s in player.queue.order[1:]]
pick = upcoming[-1]
player.play_song(pick, cat.id)
assert player.current == pick and player.mode_in(cat.id) == "shuffle"
rest = play_through(player, eng, lib)
assert rest[0] == title(lib, pick) and sorted(rest[1:]) == sorted(title(lib, s) for s in upcoming[:-1])
print("5. row ▶ during shuffle plays it now, keeps the rest: ok")

# 6. Row ▶ on the current song stops; in another category plays just that song
lib, cat, other, songs, eng, player, notes = setup()
player.play_category(cat.id); player.play_song(player.current, cat.id)
assert player.queue is None and ("stop",) in eng.calls
lib.categories[1].song_ids = [songs[2].id]
player.play_song(songs[2].id, other.id)
assert player.queue.mode == "single" and player.mode_in(other.id) == "" and not player.has_next()
assert play_through(player, eng, lib) == ["S2"] and player.queue is None
print("6. ▶ on the playing song stops; single songs end cleanly: ok")

# 7. Shuffle on/off mid-play keeps the current song
random.seed(11)
lib, cat, other, songs, eng, player, notes = setup(6)
player.play_category(cat.id); player.next(); player.next()          # on S2, in order
current = player.current
player.set_shuffle(cat.id, True)
assert player.current == current and player.mode_in(cat.id) == "shuffle"
assert player.queue.order[0] == current and sorted(player.queue.order) == sorted(cat.song_ids)
player.set_shuffle(cat.id, False)
assert player.current == current and player.queue.order == cat.song_ids and title(lib, player.current) == "S2"
assert play_through(player, eng, lib) == ["S2", "S3", "S4", "S5"]
print("7. shuffle on/off mid-song keeps it playing: ok")

# 8. Editing the category mid-play
lib, cat, other, songs, eng, player, notes = setup()
player.play_category(cat.id); player.next()                          # on S1
lib.move_song(cat.id, songs[1].id, 4)                                # drag S1 down to #4
assert title(lib, player.current) == "S1" and player.progress() == (4, 5)
lib.remove_song(cat.id, songs[1].id)                                 # remove the playing song
assert title(lib, player.current) == "S1", "it keeps playing"
assert play_through(player, eng, lib) == ["S1", "S4"], "then the song that took its place"
random.seed(5)
lib, cat, other, songs, eng, player, notes = setup(5)
player.play_category(cat.id, shuffle=True)
gone = player.queue.order[2]; lib.remove_song(cat.id, gone)
new = lib.add_song("zzzzzzzzzzz", "NEW", [cat.id])
played = play_through(player, eng, lib)
assert "NEW" in played and len(played) == 5 and lib.song(gone) is None
print("8. reorder / remove / add while playing: ok")

# 9. Failures: skip, then stop after three in a row (with songs still left)
lib, cat, other, songs, eng, player, notes = setup(7)
player.play_category(cat.id)
eng.failed.emit(player.current, "YouTube refused the audio stream (HTTP 403).")
assert title(lib, player.current) == "S1" and notes[-1].startswith("Skipped “S0”.")
eng.phaseChanged.emit(player.current, "playing")                     # S1 works: counter resets
eng.ended.emit(player.current)
for _ in range(2):
    eng.failed.emit(player.current, "Nope.")
assert player.queue is not None
eng.failed.emit(player.current, "Nope.")
assert player.queue is None and notes[-1] == "Stopped after 3 songs in a row couldn't play. Nope."
lib, cat, other, songs, eng, player, notes = setup(2)                # failing on the last song
player.play_category(cat.id); player.next(); eng.failed.emit(player.current, "Nope.")
assert player.queue is None and notes[-1] == "Couldn't play “S1”. Nope."
player.play_song(songs[0].id, cat.id); eng.failed.emit(player.current, "Gone.")
assert player.queue is None and notes[-1] == "Couldn't play “S0”. Gone."
print("9. failures skip ahead, three in a row stop: ok")

# 10. Deleting the playing category lets the song finish, then stops
lib, cat, other, songs, eng, player, notes = setup()
player.play_category(cat.id); lib.delete_category(cat.id)
assert player.queue.mode == "single" and not player.has_next()
eng.ended.emit(player.current); assert player.queue is None
print("10. deleted category: song finishes, then stop: ok")

# 11. Metadata from playback lookups reaches the library; stale engine events are ignored
lib, cat, other, songs, eng, player, notes = setup()
eng.infoResolved.emit(songs[0].video_id, {"title": "Real", "channel": "C", "duration": 99})
assert songs[0].yt_title == "Real" and songs[0].duration == 99
player.play_category(cat.id); eng.ended.emit(songs[4].id)
assert title(lib, player.current) == "S0", "events for other songs ignored"
print("11. metadata + stale events: ok")

# 12. mpv moved on to the queued song by itself (gapless)
lib, cat, other, songs, eng, player, notes = setup()
changes = []; player.changed.connect(lambda: changes.append(player.current))
player.play_category(cat.id); eng.phaseChanged.emit(player.current, "playing")
plays = sum(1 for c in eng.calls if c[0] == "play")
eng.advanced.emit(songs[1].id)
assert title(lib, player.current) == "S1" and player.phase == "playing" and player.progress() == (2, 5)
assert sum(1 for c in eng.calls if c[0] == "play") == plays, "no reload: mpv is already playing it"
assert eng.next_song is songs[2] and changes[-1] == songs[1].id
eng.advanced.emit("not-in-queue"); assert title(lib, player.current) == "S1"
print("12. gapless advance moves the queue on without reloading: ok")

# 13. Pause, seek and volume go to the engine
player.toggle_pause(); assert eng.paused and player.paused
eng.position = 50.0; player.seek_by(5); assert eng.calls[-1] == ("seek", 55.0)
player.seek_by(-80); assert eng.calls[-1] == ("seek", 0.0)
player.set_volume(30); player.set_muted(True); assert player.volume == 30 and player.muted
player.shutdown(); assert eng.calls[-1] == ("shutdown",) and player.queue is None
print("13. pause / seek / volume / shutdown: ok")
