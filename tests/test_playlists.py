import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import json, os, sys, tempfile
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, HERE)
from fakes import FakeProcess, t
from pathlib import Path
t.QProcess = FakeProcess

L = "PLrAXtmErZgOeiKm4sgNOknGvNjby9efdf"
# ── 1. Which links are playlists
cases = {
    f"https://www.youtube.com/playlist?list={L}": (L, ""),
    f"youtube.com/playlist?list={L}&si=abc": (L, ""),
    f"https://www.youtube.com/watch?v=dQw4w9WgXcQ&list={L}&index=3": (L, "dQw4w9WgXcQ"),
    f"https://music.youtube.com/playlist?list={L}": (L, ""),
    f"https://youtu.be/dQw4w9WgXcQ?list={L}": (L, "dQw4w9WgXcQ"),
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=RDdQw4w9WgXcQ": ("RDdQw4w9WgXcQ", "dQw4w9WgXcQ"),
    "https://www.youtube.com/playlist?list=WL": ("WL", ""),
}
for link, expected in cases.items():
    assert t.parse_playlist(link) == expected, (link, t.parse_playlist(link))
for link in ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://example.com/playlist?list=" + L,
             "https://www.youtube.com/playlist?list=", "https://www.youtube.com/playlist?list=bad id!", ""):
    assert t.parse_playlist(link) is None, link
assert t.playlist_url(L) == f"https://www.youtube.com/playlist?list={L}"
assert t.playlist_url("RDdQw4w9WgXcQ", "dQw4w9WgXcQ") == "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=RDdQw4w9WgXcQ"
assert "WL" in t.PRIVATE_LISTS
print("1. playlist links recognized (incl. mixes, YouTube Music, youtu.be):", len(cases), "good, 5 bad: ok")

# ── 2. Reading yt-dlp's flat playlist output
data = {"_type": "playlist", "id": L, "title": "Late Night Drive", "channel": "Some Curator", "entries": [
    {"id": "aaaaaaaaaaa", "title": "First", "duration": 201.6, "channel": "Band A"},
    {"id": "bbbbbbbbbbb", "title": "[Deleted video]", "duration": None},
    {"id": "ccccccccccc", "title": "[Private video]"},
    {"id": "ddddddddddd", "title": "Members only", "availability": "subscriber_only"},
    {"id": "eeeeeeeeeee", "title": "Second", "duration": "180", "uploader": "Band E"},
    {"id": "aaaaaaaaaaa", "title": "First again"},                     # duplicate
    {"url": "https://www.youtube.com/watch?v=fffffffffff", "title": "Third"},
    {"id": "bad", "title": "broken"}, "junk"]}
entries, unavailable = t.playlist_entries(data)
assert [e["video_id"] for e in entries] == ["aaaaaaaaaaa", "eeeeeeeeeee", "fffffffffff"] and unavailable == 3
assert entries[0] == {"video_id": "aaaaaaaaaaa", "title": "First", "channel": "Band A", "duration": 202}
assert entries[1]["duration"] == 180 and entries[1]["channel"] == "Band E" and entries[2]["duration"] is None
print("2. playable videos kept in order; deleted/private/members-only and duplicates left out: ok")

# ── 3. The job
job = t.PlaylistJob(L); done = []; job.done.connect(done.append); job.start()
p = FakeProcess.all[-1]
assert p.program == "yt-dlp" and p.args[:2] == ["-J", "--flat-playlist"] and p.args[-1] == t.playlist_url(L)
p.out = json.dumps(data).encode(); p.exit(0)
assert done == [job] and job.title == "Late Night Drive" and job.channel == "Some Curator" and len(job.entries) == 3 and not job.error
for err, expect in ((b"ERROR: [youtube:tab] PLx: The playlist does not exist.\n", "private or doesn't exist"),
                    (b"ERROR: [youtube:tab] PLx: Sign in to confirm you\xe2\x80\x99re not a bot\n", "not a bot")):
    j = t.PlaylistJob(L); j.start(); FakeProcess.all[-1].err = err; FakeProcess.all[-1].exit(1)
    assert expect in j.error, j.error
j = t.PlaylistJob(L); j.start(); FakeProcess.all[-1].out = json.dumps({"_type": "playlist", "title": "x", "entries": []}).encode(); FakeProcess.all[-1].exit(0)
assert j.error == "This playlist has no videos that can be played."
print("3. job reads title, owner and videos; explains private, missing and bot-check failures: ok")

# ── 4. Importing into the library
lib = t.Library(Path(base) / "lib.json")
gym = lib.add_category("Gym")
old = lib.add_song("eeeeeeeeeee", "My custom E", [gym.id])            # already in the library
other = lib.add_song("zzzzzzzzzzz", "", [gym.id])                     # gym: zzz, eee(custom)
new = lib.add_category("Late Night Drive")
added = lib.import_songs(entries, [new.id, gym.id])
assert [lib.song(s).video_id for s in new.song_ids] == ["aaaaaaaaaaa", "eeeeeeeeeee", "fffffffffff"], "playlist order"
assert new.song_ids[1] == old.id and lib.song(old.id).display_title == "My custom E", "existing song reused"
assert [lib.song(s).video_id for s in gym.song_ids] == ["aaaaaaaaaaa", "fffffffffff", "zzzzzzzzzzz", "eeeeeeeeeee"]
assert added == {new.id: 3, gym.id: 2}, added
assert lib.song(new.song_ids[0]).yt_title == "First" and lib.song(new.song_ids[0]).duration == 202
again = lib.import_songs(entries, [new.id]); assert again == {new.id: 0} and len(new.song_ids) == 3, "re-import adds nothing"
reloaded = t.Library(Path(base) / "lib.json")
assert reloaded.category(new.id).song_ids == new.song_ids and len(reloaded.songs) == 4
print("4. import keeps order, skips songs a category already has, reuses existing songs, saves: ok")

assert t.import_summary(lib, {new.id: 3}, 3, 0, new) == "Imported 3 songs into “Late Night Drive”."
assert t.import_summary(lib, {gym.id: 2}, 3, 3, None) == "Added 2 songs to “Gym”. 1 was already there. 3 unavailable videos left out."
assert t.import_summary(lib, {gym.id: 1, new.id: 1}, 1, 0, None) == "Added 1 song to 2 categories."
print("5. summaries say what happened: ok")

# ── 6. The prompt and the whole import, through the real window
sys.path.insert(0, ROOT)
t.missing_tools = lambda: ""
ctx = t.Ctx()
wanted = []; ctx.cache.want = lambda vid, prio, force=False: wanted.append((vid, prio))
gym2 = ctx.library.add_category("Gym")
win = t.MainWindow(ctx); ctx.window = win
win._menu_chosen("playlist")
sheet = win._overlay.card
assert isinstance(sheet, t.PlaylistSheet) and not sheet.primary.isEnabled()
sheet._link_changed("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
assert "single video" in sheet.link_hint.text() and sheet.link_hint.property("error") is True
sheet._link_changed("https://www.youtube.com/playlist?list=WL")
assert "belongs to your account" in sheet.link_hint.text() and sheet.job is None
sheet._link_changed(f"https://www.youtube.com/playlist?list={L}")
job = sheet.job; p = FakeProcess.all[-1]
assert job is not None and sheet.preview.title.full_text == "Looking up the playlist…" and not sheet.primary.isEnabled()
p.out = json.dumps(data).encode(); p.exit(0)
assert sheet.result is job and sheet.primary.isEnabled()
assert sheet.preview.title.full_text == "Late Night Drive"
assert sheet.preview.channel.full_text == "3 songs, 6 min, by Some Curator. 3 unavailable will be left out"
sheet.on_primary()
assert sheet._step == 2 and sheet.primary.text() == "Import 3 songs"
assert sheet.new_check.isChecked() and sheet.name_input.text() == "Late Night Drive", "new category, named after it"
sheet.name_input.setText("   "); sheet._validate(); assert not sheet.primary.isEnabled(), "a new category needs a name"
sheet.new_check.setChecked(False); sheet._validate(); assert not sheet.primary.isEnabled(), "needs somewhere to go"
sheet.checks[0].setChecked(True); sheet._validate(); assert sheet.primary.isEnabled()
sheet.new_check.setChecked(True); sheet.name_input.setText("Drive"); sheet._validate(); assert sheet.primary.isEnabled()
print("6. import prompt: rejects video and private links, previews the playlist, needs a destination: ok")

sheet.on_primary()
created = next(c for c in ctx.library.categories if c.title == "Drive")
assert [ctx.library.song(s).video_id for s in created.song_ids] == ["aaaaaaaaaaa", "eeeeeeeeeee", "fffffffffff"]
assert len(gym2.song_ids) == 3 and win._overlay is None
assert win.current_page == created.id, "opens the new category"
assert {v for v, _ in wanted} >= {"aaaaaaaaaaa", "eeeeeeeeeee", "fffffffffff"}, "queued for instant play"
assert created.id in win.sidebar.tabs and win.sidebar.tabs[created.id]._count == "3"
print("7. importing creates the category, fills both, opens it, saves the songs: ok")

win.show_page(gym2.id); win.open_import_playlist(); s2 = win._overlay.card
assert [c.category_id for c in s2.checks if c.isChecked()] == [gym2.id] and not s2.new_check.isChecked(), "on a page: that category"
win._overlay.dismiss()

win.open_add_song(); add = win._overlay.card
add._link_changed(f"https://www.youtube.com/watch?v=dQw4w9WgXcQ&list={L}")
assert add.video_id == "dQw4w9WgXcQ" and not add.list_hint.isHidden(), "notes that only this video is added"
add._link_changed(f"https://www.youtube.com/playlist?list={L}")
assert add.video_id is None and add.link_hint.text() == t.PLAYLIST_LINK_ERROR and add.list_hint.isHidden()
print("8. Add Song points playlist links to Import Playlist: ok")
