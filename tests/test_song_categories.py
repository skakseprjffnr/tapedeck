import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, sys, tempfile
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
from test_queue import FakeEngine
print("---- song categories ----")

ctx = t.Ctx(); eng = FakeEngine(); ctx.player = t.Player(ctx.library, engine=eng)
ctx.cache.want = lambda *a, **k: None
lib = ctx.library
gym, chill, drive, focus = (lib.add_category(n) for n in ("Gym", "Chill", "Drive", "Focus"))
song = lib.add_song("aaaaaaaaaaa", "Anthem", [gym.id, chill.id])
other = lib.add_song("bbbbbbbbbbb", "", [drive.id])
twin = lib.add_song("aaaaaaaaaaa", "Anthem (again)", [focus.id])      # same video, separate entry
changes = []; lib.categorySongsChanged.connect(changes.append)

assert lib.has_video(gym.id, "aaaaaaaaaaa") and lib.has_video(focus.id, "aaaaaaaaaaa")
assert not lib.has_video(drive.id, "aaaaaaaaaaa")
added, removed = lib.set_song_categories(song, [gym.id, drive.id])
assert added == [drive.id] and sorted(removed) == sorted([chill.id, focus.id])
assert drive.song_ids[0] == song.id, "added at the top"
assert song.id not in chill.song_ids and twin.id not in focus.song_ids, "the video leaves unticked ones"
assert gym.song_ids == [song.id] and sorted(changes) == sorted([drive.id, chill.id, focus.id])
assert lib.song(twin.id) is None, "the separate entry is gone with its last category"
again = t.Library(t.LIBRARY_FILE)
assert again.category(drive.id).song_ids == [song.id, other.id], "saved"
assert lib.set_song_categories(song, [gym.id, drive.id]) == ([], []), "no change, no save"
print("1. set a song's categories: adds to the top, removes everywhere unticked, saves: ok")

assert t.membership_summary(lib, [drive.id], []) == "Added to “Drive”."
assert t.membership_summary(lib, [], [chill.id, focus.id]) == "Removed from “Chill” and “Focus”."
assert t.membership_summary(lib, [drive.id, chill.id, focus.id], [gym.id]) == "Added to 3 categories, and removed from “Gym”."
print("2. the confirmation says what changed: ok")

win = t.MainWindow(ctx); ctx.window = win
row = win.cards[gym.id].list.row_for(song.id)
win.open_song_categories(row.song_id)                 # what the row's right-click item runs
sheet = win._overlay.card
assert isinstance(sheet, t.SongCategoriesSheet) and sheet.title_label.text() == "Add to categories"
assert sheet.primary.text() == "Save" and sheet.preview.title.full_text == "Anthem"
assert {c.category_id for c in sheet.checks if c.isChecked()} == {gym.id, drive.id}, "where it is now"
assert not sheet.primary.isEnabled(), "nothing changed yet"
for check in sheet.checks:
    check.setChecked(False)
sheet._validate()
assert not sheet.primary.isEnabled() and sheet.hint.text() == t.KEEP_ONE_HINT and sheet.hint.property("error") is True
next(c for c in sheet.checks if c.category_id == focus.id).setChecked(True)
next(c for c in sheet.checks if c.category_id == gym.id).setChecked(True)
sheet._validate()
assert sheet.primary.isEnabled() and sheet.hint.text() == t.SONG_CATEGORIES_HINT
sheet.on_primary()
assert win._overlay is None and focus.song_ids[0] == song.id and song.id not in drive.song_ids
assert win.toast.text() == "Added to “Focus”, and removed from “Drive”."
assert win.sidebar.tabs[focus.id]._count == "1" and win.sidebar.tabs[drive.id]._count == "1"
assert win.cards[focus.id].list.rows[0].song_id == song.id, "the card shows it straight away"
print("3. right-click → Add to categories: shows where it is, needs one, applies and confirms: ok")

win.show_page(chill.id)
t.toggle_category_play(ctx.player, focus.id); eng.phaseChanged.emit(ctx.player.current, "playing")
lib.remove_song(focus.id, song.id); lib.remove_song(gym.id, song.id)   # now in no category, still playing
assert lib.song(song.id) is None and ctx.player.current_song is song
win.open_song_categories(song.id)                     # from the bottom bar's right-click menu
sheet = win._overlay.card
assert not any(c.isChecked() for c in sheet.checks) and not sheet.primary.isEnabled()
next(c for c in sheet.checks if c.category_id == chill.id).setChecked(True); sheet._validate(); sheet.on_primary()
assert lib.song(song.id) is song and chill.song_ids == [song.id], "a removed song can be put back from the bar"
assert win.pages[chill.id].list.rows[0].song_id == song.id
print("4. the playing song can be re-added from the bottom bar even after removal: ok")

win._menu_chosen("song"); add = win._overlay.card
assert isinstance(add.picker, t.CategoryPicker) and len(add.checks) == 4, "Add Song shares the picker"
assert [c.category_id for c in add.checks if c.isChecked()] == [chill.id], "still pre-ticks the open page"
win._overlay.dismiss()
print("5. Add Song and Import Playlist use the same picker: ok")
