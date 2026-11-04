import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import sys, tempfile
from pathlib import Path
sys.path.insert(0, HERE)
from fakes import FakeProcess, t
t.QProcess = FakeProcess

base = Path(tempfile.mkdtemp())
folder = base / "audio"; folder.mkdir()
(folder / "aaaaaaaaaaa.webm").write_bytes(b"x" * 1000)
(folder / "bbbbbbbbbbb.webm.part").write_bytes(b"x" * 50)       # interrupted save
(folder / "notes.txt").write_text("not a song")
settings = t.Settings(base / "settings.json")
cache = t.AudioCache(folder, settings)
saved, failed = [], []
cache.saved.connect(saved.append); cache.failed.connect(lambda v, m: failed.append((v, m)))

assert cache.path_for("aaaaaaaaaaa") == folder / "aaaaaaaaaaa.webm" and cache.size_bytes() == 1000
assert not (folder / "bbbbbbbbbbb.webm.part").exists() and (folder / "notes.txt").exists()
print("1. finds saved songs, clears interrupted saves: ok")

def jobs(): return [p for p in FakeProcess.all if p.program == "yt-dlp" and "--print" in p.args]
def job_for(vid): return [p for p in jobs() if p.args[-1].endswith(vid)][-1]
def finish(vid, ext="webm"):
    path = folder / f"{vid}.{ext}"; path.write_bytes(b"y" * 4000)
    p = job_for(vid); p.out = (str(path) + "\n").encode(); p.exit(0)

cache.want("aaaaaaaaaaa", t.Priority.NOW); assert not jobs(), "already saved"
cache.want("ccccccccccc", t.Priority.BACKGROUND); cache.want("ddddddddddd", t.Priority.BACKGROUND)
cache.want("eeeeeeeeeee", t.Priority.BACKGROUND); cache.want("fffffffffff", t.Priority.NOW)
assert len(jobs()) == 2, "two at a time"
a = job_for("ccccccccccc").args
assert a[:2] == ["-f", "bestaudio/best"] and a[a.index("-P") + 1] == str(folder)
assert a[a.index("-o") + 1] == "%(id)s.%(ext)s" and "after_move:filepath" in a and "--no-simulate" in a
finish("ccccccccccc")
assert saved == ["ccccccccccc"] and cache.path_for("ccccccccccc") is not None
assert jobs()[-1].args[-1].endswith("fffffffffff"), "the urgent song jumps the queue"
finish("ddddddddddd"); finish("fffffffffff")
assert jobs()[-1].args[-1].endswith("eeeeeeeeeee") and cache.busy()
finish("eeeeeeeeeee", "m4a")
assert not cache.busy() and cache.size_bytes() == 1000 + 4 * 4000
print("2. two at a time, most urgent first: ok")

cache.want("ggggggggggg", t.Priority.BACKGROUND)
p = job_for("ggggggggggg"); p.err = b"ERROR: [youtube] ggggggggggg: Video unavailable\n"; p.exit(1)
assert failed[-1] == ("ggggggggggg", "This video is no longer available on YouTube.")
n = len(jobs()); cache.want("ggggggggggg", t.Priority.BACKGROUND); assert len(jobs()) == n, "no immediate retry"
cache.want("ggggggggggg", t.Priority.NOW); assert len(jobs()) == n + 1, "unless you ask for it"
job_for("ggggggggggg").exit(1)
print("3. failures wait before retrying (unless you click the song): ok")

cache.want("hhhhhhhhhhh", t.Priority.BACKGROUND)
p = job_for("hhhhhhhhhhh"); p.err = b"ERROR: [youtube] h: Sign in to confirm you\xe2\x80\x99re not a bot.\n"; p.exit(1)
n = len(jobs()); cache.want("iiiiiiiiiii", t.Priority.BACKGROUND)
assert len(jobs()) == n and cache.busy(), "background saving pauses after a bot check"
cache.want("jjjjjjjjjjj", t.Priority.NOW); assert len(jobs()) == n + 1, "songs you play still get saved"
finish("jjjjjjjjjjj")
cache._paused_until = 0; cache._pump(); assert job_for("iiiiiiiiiii").started, "resumes later"
finish("iiiiiiiiiii")
print("4. backs off when YouTube asks for a bot check: ok")

cache.set_enabled(False)
assert t.Settings(base / "settings.json").get("save_songs", True) is False
n = len(jobs()); cache.want("kkkkkkkkkkk", t.Priority.UPCOMING); assert len(jobs()) == n
cache.want("kkkkkkkkkkk", t.Priority.NOW, force=True); assert len(jobs()) == n + 1
finish("kkkkkkkkkkk"); cache.set_enabled(True)
print("5. saving can be turned off (playback can still force a save): ok")

lib = t.Library(base / "library.json")
x = lib.add_category("X"); y = lib.add_category("Y")
ids = []
for vid in ("ccccccccccc", "ddddddddddd", "lllllllllll"): lib.add_song(vid, "", [x.id])
lib.add_song("mmmmmmmmmmm", "", [y.id])
x.song_ids.reverse()                                   # top to bottom: c, d, l
cache.MAX_ACTIVE = 0; cache.want_library(lib)
order = [vid for _, _, vid in sorted(cache._heap)]
assert order == ["mmmmmmmmmmm", "lllllllllll"], order  # c and d already saved; Y's top song comes first
cache.MAX_ACTIVE = 2; cache._heap.clear(); cache._queued.clear()
print("6. library queued top songs first, a category at a time: ok")

forgotten = []
lib.videosForgotten.connect(lambda v: (forgotten.extend(v), cache.forget(v)))
song_d = next(s for s in lib.songs.values() if s.video_id == "ddddddddddd")
lib.remove_song(x.id, song_d.id)
assert forgotten == ["ddddddddddd"] and not (folder / "ddddddddddd.webm").exists()
dup = lib.add_song("ccccccccccc", "", [y.id])           # same video in two categories
lib.remove_song(y.id, dup.id); assert "ccccccccccc" not in forgotten and cache.path_for("ccccccccccc")
cache.keep_only({"ccccccccccc"})
assert sorted(cache.files) == ["ccccccccccc"] and not (folder / "aaaaaaaaaaa.webm").exists()
cache.clear(); assert not cache.files and [p.name for p in folder.iterdir()] == ["notes.txt"], "only songs are deleted"
print("7. removed songs and leftovers are deleted from disk: ok")
