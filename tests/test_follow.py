import os, sys, tempfile, time
from pathlib import Path
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
from test_v9 import Sig
from test_queue import FakeEngine
print("---- following YouTube playlists ----")

jobs = []
class FakePlaylistJob:
    """Stands in for reading a playlist: the test says what YouTube answered."""
    def __init__(self, list_id, video_id="", parent=None):
        self.list_id, self.video_id = list_id, video_id
        self.done = Sig(); self.entries = []; self.title = ""; self.error = ""; self.unavailable = 0
        self.subtitle = self.share_id = self.channel = ""; self.kind = "playlist"
        self.started = self.cancelled = False; jobs.append(self)
    def start(self): self.started = True
    def cancel(self): self.cancelled = True
    def deleteLater(self): pass
    def answer(self, ids, title="Workout mix", error=""):
        self.entries = [{"video_id": vid, "title": vid.upper(), "duration": 200} for vid in ids]
        self.title, self.error = title, error
        self.done.emit(self)
t.PlaylistJob = FakePlaylistJob

ctx = t.Ctx(); lib = ctx.library
gym = lib.add_category("Gym")
lib.follow(gym.id, "PLgym")
assert lib.category(gym.id).follow.seen is None
again = t.Library(lib.path)
follow = again.category(gym.id).follow
assert follow is not None and follow.list_id == "PLgym" and follow.seen is None, "kept in library.json"
assert t.read_follow({"list": "bad id!"}) is None and t.read_follow("nonsense") is None
assert t.read_follow({"list": "PLok", "seen": ["aaaaaaaaaaa", 5, "not-an-id"]}).seen == ["aaaaaaaaaaa"]
print("1. a category remembers the playlist it follows; damaged records are ignored: ok")

follower = ctx.follower
results = []; follower.checked.connect(lambda cid, n, entries, problem: results.append((cid, n, problem)))
follower.check()
assert jobs[-1].list_id == "PLgym" and jobs[-1].started and follower.busy(gym.id)
jobs[-1].answer(["aaaaaaaaaaa", "bbbbbbbbbbb"])
assert results[-1] == (gym.id, 0, "") and not lib.category(gym.id).song_ids, "the first look only notes what's there"
assert lib.category(gym.id).follow.title == "Workout mix" and not follower.busy()
follower.check([gym.id]); jobs[-1].answer(["ccccccccccc", "aaaaaaaaaaa", "bbbbbbbbbbb"])
videos = lambda cid: [lib.song(sid).video_id for sid in lib.category(cid).song_ids]
assert results[-1] == (gym.id, 1, "") and videos(gym.id) == ["ccccccccccc"], "a new song comes in"
lib.remove_song(gym.id, lib.category(gym.id).song_ids[0])  # you take it out
follower.check([gym.id]); jobs[-1].answer(["ccccccccccc", "ddddddddddd"])
assert videos(gym.id) == ["ddddddddddd"], "a song taken out of the category stays out"
follower.check([gym.id]); jobs[-1].answer(["eeeeeeeeeee"])
assert videos(gym.id) == ["eeeeeeeeeee", "ddddddddddd"], "songs taken out of the playlist stay"
follower.check([gym.id]); jobs[-1].answer([], error="This playlist is private.")
assert results[-1] == (gym.id, 0, "This playlist is private.") and lib.category(gym.id).follow.problem
print("2. only songs never seen in the playlist come in; removals stay as they are; failures are noted: ok")

chill = lib.add_category("Chill"); lib.follow(chill.id, "PLchill", seen=[])
before = len(jobs)
follower.check()
assert len(jobs) == before + 1 and follower.busy(chill.id), "one playlist at a time"
jobs[-1].answer(["fffffffffff"])
jobs[-1].answer(["fffffffffff"])
assert videos(chill.id) == ["fffffffffff"], "followed with its current songs: they come in"
lib.unfollow(chill.id); assert lib.category(chill.id).follow is None and videos(chill.id) == ["fffffffffff"]
print("3. several playlists are checked one after another; stopping keeps the songs: ok")

# ── The window
ctx.player = t.Player(ctx.library, engine=FakeEngine()); ctx.cache.want = lambda *a, **k: None
win = t.MainWindow(ctx); ctx.window = win
messages = []; win.toast.show_message = messages.append
pinned = []; ctx.cache.pin = lambda ids, choice=None: pinned.extend(ids)
fetched = []; win._fill_in = lambda entries: fetched.extend(e["video_id"] for e in entries)
win.check_playlists(quiet=True); jobs[-1].answer(["eeeeeeeeeee", "ddddddddddd"])
assert messages == [], "on launch, nothing new: nothing said"
win.check_playlists(quiet=True); jobs[-1].answer(["ggggggggggg", "eeeeeeeeeee"])
assert messages[-1] == "Added 1 song to “Gym”." and pinned == ["ggggggggggg"] and fetched == ["ggggggggggg"]
win.check_playlists(gym.id); jobs[-1].answer(["ggggggggggg"])
assert messages[-1] == "No new songs in “Gym”.", messages[-1]
ctx.settings.set("add_video", True); queued = []; ctx.videos.download = lambda vid, q, f: queued.append((vid, q, f))
win.check_playlists(); jobs[-1].answer(["hhhhhhhhhhh"])
assert queued == [("hhhhhhhhhhh", "720", "mp4")], "new songs follow Add song's download choices"
ctx.settings.set("add_video", False)
win.check_playlists(); jobs[-1].answer([], error="YouTube took too long.")
assert messages[-1].startswith("Couldn't check the playlist of “Gym”: YouTube took too long.")
print("4. the launch check speaks only when something changed; checks by hand always answer: ok")

class Menu:
    def __init__(self): self.actions = []
    def addAction(self, text):
        class Action:
            def __init__(self, text): self.text, self.enabled = text, True
            def setEnabled(self, on): self.enabled = on
        action = Action(text); self.actions.append(action); return action
menu = Menu(); actions = t.add_follow_actions(menu, ctx, gym.id)
assert [a.text for a in menu.actions] == ["Check for new songs", "Stop following the playlist"]
menu = Menu(); actions = t.add_follow_actions(menu, ctx, chill.id)
assert [a.text for a in menu.actions] == ["Follow a YouTube playlist…"] and list(actions.values()) == ["follow"]
sheet = t.FollowSheet(ctx, chill.id)
sheet.link_input.text = lambda: "https://www.youtube.com/watch?v=aaaaaaaaaaa"; sheet._validate()
assert "isn't a link to a YouTube playlist" in sheet.link_hint.text()
sheet.link_input.text = lambda: "https://www.youtube.com/watch?v=aaaaaaaaaaa&list=RDaaaaaaaaaaa"; sheet._validate()
assert "Mix" in sheet.link_hint.text()
enabled = []; sheet.primary.setEnabled = enabled.append; sheet.primary.isEnabled = lambda: enabled[-1]
sheet.link_input.text = lambda: "https://music.youtube.com/playlist?list=PLnew123"; sheet._validate()
assert enabled[-1] is True and sheet.list_id() == "PLnew123"
win.open_follow(chill.id); follow_sheet = win._overlay.card
follow_sheet.submitted.emit("PLnew123", False)
assert lib.category(chill.id).follow.list_id == "PLnew123" and jobs[-1].list_id == "PLnew123", "checked straight away"
jobs[-1].answer(["iiiiiiiiiii"]); assert videos(chill.id) == ["fffffffffff"], "without its current songs, they're only noted"
win.follow_action(chill.id, "unfollow"); assert lib.category(chill.id).follow is None and "Stopped following" in messages[-1]
print("5. menus offer follow, check and stop; the prompt refuses Mixes and other links: ok")

# ── Importing a playlist can follow it
playlist = FakePlaylistJob("PLimport"); playlist.entries = [{"video_id": "jjjjjjjjjjj", "title": "J", "duration": 100}]
playlist.title = "Imported mix"
win.open_import_playlist(); import_sheet = win._overlay.card
import_sheet.result = playlist; import_sheet._show_step(2)
visible = {}; import_sheet.follow_check.isVisible = lambda: True
import_sheet.follow_check.isChecked = lambda: True
import_sheet.submitted.emit(playlist, "Imported mix", [], "")
created = next(c for c in lib.categories if c.title == "Imported mix")
assert created.follow and created.follow.list_id == "PLimport" and created.follow.seen == ["jjjjjjjjjjj"]
assert ctx.settings.get("follow_imports", False) is True and "later come in too" in messages[-1]
print("6. importing a playlist can follow it, and the choice is remembered: ok")

sidebar = win.sidebar if hasattr(win, "sidebar") else None
shown = []
if sidebar is not None:
    sidebar.check_button.setVisible = shown.append; sidebar.sync_check()
    assert shown[-1] is True, "the check-all button shows while anything is followed"
page = t.CategoryPage(ctx, created.id)
tips, seen_visible = [], []
page.check_button.setToolTip = tips.append; page.check_button.setVisible = seen_visible.append
page.sync_check()
assert seen_visible[-1] is True and tips[-1] == "Check “Imported mix” for new songs"
assert "follows “Imported mix”" in page.meta.text()
print("7. a check button for all playlists, and one on each following category's page: ok")
