import json, os, sys, tempfile
from pathlib import Path
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import bpb as t
t.missing_tools = lambda: ""
from test_queue import FakeEngine
print("---- 1.2: BPB, and syncing with the phone both ways ----")

# ── The new name, and everything from before it still works
ctx = t.Ctx(); lib = ctx.library
gym = lib.add_category("Gym"); lib.add_song("aaaaaaaaaaa", "A", [gym.id])
assert t.APP_NAME == "BPB" and t.APP_ID == "bpb"
code = t.make_share_code(lib, gym); library_code = t.make_library_code(lib)
assert code.startswith("bpb:1:") and library_code.startswith("bpb:lib:1:")
old_code = "tapedeck:1:" + code[len("bpb:1:"):]; old_library = "TAPEDECK:lib:1:" + library_code[len("bpb:lib:1:"):]
assert t.looks_like_share_code(old_code) and t.read_share_code(old_code).entries[0]["video_id"] == "aaaaaaaaaaa"
assert t.looks_like_library_code(old_library) and t.read_library_code(old_library)[0].title == "Gym"
print("1. codes start with bpb: now, and Tapedeck's codes still read: ok")

home = Path(tempfile.mkdtemp())
saved_env = dict(os.environ)
os.environ.update(XDG_DATA_HOME=str(home / "share"), XDG_CACHE_HOME=str(home / "cache"), XDG_STATE_HOME=str(home / "state"))
(home / "share" / "tapedeck").mkdir(parents=True); (home / "cache" / "tapedeck" / "audio").mkdir(parents=True)
(home / "share" / "tapedeck" / "library.json").write_text('{"songs": {}, "categories": []}')
(home / "cache" / "tapedeck" / "audio" / "aaaaaaaaaaa.webm").write_bytes(b"song")
(home / "share" / "tapedeck" / "settings.json").write_text(json.dumps(
    {"downloads_dir": str(home / "cache" / "tapedeck" / "audio"), "volume": 60}))
moved = t.move_old_folders()
assert {new.name for _old, new in moved} == {"bpb"} and len(moved) == 2
assert (home / "share" / "bpb" / "library.json").exists() and not (home / "share" / "tapedeck").exists()
assert (home / "cache" / "bpb" / "audio" / "aaaaaaaaaaa.webm").read_bytes() == b"song"
settings = json.loads((home / "share" / "bpb" / "settings.json").read_text())
assert settings["downloads_dir"] == str(home / "cache" / "bpb" / "audio") and settings["volume"] == 60
assert t.move_old_folders() == [], "only once"
(home / "share" / "tapedeck").mkdir(); assert t.move_old_folders() == [] and (home / "share" / "tapedeck").exists(), "BPB's own folder is never replaced"
os.environ.clear(); os.environ.update(saved_env)
print("2. Tapedeck's folders become BPB's on first start, and a songs folder setting follows: ok")

# ── Syncing: the merge
def phone_category(share_id, title, songs, subtitle=""):
    return {"i": share_id, "n": title, "d": subtitle, "s": [[v, 180, v.upper(), "Band"] for v in songs]}
def videos(category_id):
    return [lib.song(sid).video_id for sid in lib.category(category_id).song_ids]
def state():  # the library as the phone gets it, in a library code's JSON shape
    return t._unpack_code(t.make_library_code(lib), t.LIBRARY_PREFIX)
lib.add_song("bbbbbbbbbbb", "B", [gym.id])  # Gym: b, a
chill = lib.add_category("Chill"); lib.add_song("ccccccccccc", "C", [chill.id])
gym_id = lib.ensure_share_id(gym.id)
phone = {"c": [phone_category(gym_id, "Gym", ["ddddddddddd", "aaaaaaaaaaa"]),       # added d
               phone_category("", "Chill", ["eeeeeeeeeee"]),                         # from before ids existed
               phone_category("0123456789ab", "Road trip", ["fffffffffff"])]}        # made on the phone
result = t.sync_libraries(lib, phone, None)
assert videos(gym.id) == ["ddddddddddd", "bbbbbbbbbbb", "aaaaaaaaaaa"], "the first sync only adds"
assert [c.title for c in lib.categories] == ["Gym", "Chill", "Road trip"], "Chill matched by name, not doubled"
assert videos(chill.id) == ["eeeeeeeeeee", "ccccccccccc"]
road = next(c for c in lib.categories if c.title == "Road trip")
assert road.share_id == "0123456789ab" and videos(road.id) == ["fffffffffff"]
song = next(lib.song(sid) for sid in road.song_ids)
assert song.yt_title == "FFFFFFFFFFF" and song.channel == "Band" and song.duration == 180, "with the phone's details"
assert result.added_here == 3 and result.new_categories == 1 and not result.removed_here and not result.deleted_here
print("3. the first sync adds both ways, matches old phone categories by name, keeps details: ok")

last = state()  # what both have after that sync
gym_now = next(c for c in last["c"] if c["i"] == gym_id)
lib.add_song("ggggggggggg", "G", [gym.id])                                           # here: g added
lib.remove_song(gym.id, next(sid for sid in lib.category(gym.id).song_ids if lib.song(sid).video_id == "bbbbbbbbbbb"))  # here: b removed
phone_gym = [v[0] for v in gym_now["s"]]
phone_gym = ["hhhhhhhhhhh"] + [v for v in phone_gym if v != "aaaaaaaaaaa"]        # phone: h added, a removed
phone = {"c": [phone_category(gym_id, "Gym days", phone_gym)]
         + [c for c in last["c"] if c["i"] != gym_id]}
result = t.sync_libraries(lib, phone, last)
assert videos(gym.id) == ["hhhhhhhhhhh", "ggggggggggg", "ddddddddddd"], videos(gym.id)
assert lib.category(gym.id).title == "Gym days" and result.renamed_here == 1 and result.removed_here == 1
print("4. later syncs keep both sides' additions and removals, and the phone's renames: ok")

last = state()
lib.rename_category(chill.id, title="Chill out")
phone = {"c": [dict(c, n="Relax") if c["n"] == "Chill" else c for c in last["c"]]}
t.sync_libraries(lib, phone, last)
assert lib.category(chill.id).title == "Chill out", "renamed on both: this side's name stays"
last = state()
phone = {"c": [c for c in last["c"] if c["n"] != "Road trip"]}                       # deleted on the phone
result = t.sync_libraries(lib, phone, last)
assert result.deleted_here == 1 and all(c.title != "Road trip" for c in lib.categories)
last = state()
lib.add_song("iiiiiiiiiii", "I", [chill.id])                                         # changed here...
phone = {"c": [c for c in last["c"] if c["n"] != "Chill out"]}                       # ...deleted there
t.sync_libraries(lib, phone, last)
assert any(c.title == "Chill out" for c in lib.categories), "changed here: not deleted for the phone"
last = state()
lib.delete_category(gym.id)                                                          # deleted here
t.sync_libraries(lib, last, last)
assert all(c.title != "Gym days" for c in lib.categories), "deleted here, untouched there: stays gone"
print("5. deletions go both ways, except for a category the other side changed: ok")

# ── Over the network: the sync route
transfer = t.PhoneTransfer(t.make_library_code(lib), {}, None, library=lib)
replies = []; transfer._reply = lambda connection, status, body, head_only=False, extra="": replies.append((status, body))
results = []; transfer.synced.connect(results.append)
request = {"library": {"c": [phone_category("abcdefabcdef", "Phone mix", ["jjjjjjjjjjj"])] + last["c"]}, "base": last}
transfer._route(None, "POST", f"/y/{transfer.token}", {}, json.dumps(request).encode())
status, body = replies[-1]; answer = json.loads(body)
assert status == "200 OK" and answer["added_here"] == 1 and answer["new_categories"] == 1
assert t.read_library_code(answer["code"])[-1].title == "Phone mix" and results[-1].arrived[0]["video_id"] == "jjjjjjjjjjj"
transfer._route(None, "POST", f"/y/{transfer.token}", {}, b"not json")
assert replies[-1][0].startswith("400")
one_way = t.PhoneTransfer(t.make_library_code(lib), {}, None)
one_way._reply = transfer._reply
one_way._route(None, "POST", f"/y/{one_way.token}", {}, json.dumps(request).encode())
assert replies[-1][0].startswith("404"), "without a library to merge into, it only sends"
print("6. the phone syncs over the transfer's address; damaged requests are turned away: ok")

ctx.player = t.Player(ctx.library, engine=FakeEngine()); ctx.cache.want = lambda *a, **k: None
win = t.MainWindow(ctx); ctx.window = win
pinned = []; ctx.cache.pin = lambda ids, choice=None: pinned.extend(ids)
win._fill_in = lambda entries: None
win.open_phone(); sheet = win._overlay.card
texts = []; sheet.status.setText = texts.append
sheet._synced(t.SyncResult(added_here=2, removed_here=1, arrived=[{"video_id": "kkkkkkkkkkk"}]))
assert texts[-1].startswith("Synced: 2 songs came from your phone; 1 song removed there") and pinned == ["kkkkkkkkkkk"]
assert sheet.title_label.text() == "Sync with your phone"
print("7. the prompt says what the sync did, and songs from the phone are saved like any added song: ok")
