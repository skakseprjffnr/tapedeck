import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, sys, tempfile
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/data"; os.environ["XDG_CACHE_HOME"] = base + "/cache"
sys.path.insert(0, ROOT)
import tapedeck as t

ctx = t.Ctx(); win = t.MainWindow(ctx); ctx.window = win
lib, fetcher = ctx.library, ctx.fetcher
assert win.empty.isVisible() and not win.cards

# 1. + menu → Add Song with no categories → message
win.toggle_menu()
assert isinstance(win._overlay, t.MenuOverlay)
win._overlay._choose("song")
assert win._overlay is None and win.toast.text() == "Add a category first"
print("1. 'Add a category first': ok")

# 2. Add Category: Next disabled until a title is typed; subtitle optional
win._menu_chosen("category")
sheet = win._overlay.card; assert isinstance(sheet, t.CategorySheet)
sheet._validate(); assert not sheet.primary.isEnabled()
sheet.title_input.setText("Late-night drives"); sheet._validate(); assert sheet.primary.isEnabled()
sheet.on_primary()
assert win._overlay is None and len(win.cards) == 1 and not win.empty.isVisible()
card = next(iter(win.cards.values()))
assert card.title.text == "Late-night drives"
assert card.subtitle.isHidden(), "no subtitle → hidden"
win._menu_chosen("category"); s = win._overlay.card
s.title_input.setText("Gym"); s.subtitle_input.setText("Loud"); s._validate(); s.on_primary()
assert [c.title for c in lib.categories] == ["Late-night drives", "Gym"]
cat_a, cat_b = lib.categories
print("2. Add Category (title + optional subtitle): ok")

# 3. Add Song: link validation, step 2 checkboxes, adds to top of chosen categories
def add_song(link, title, picks):
    win._menu_chosen("song"); sh = win._overlay.card; assert isinstance(sh, t.SongSheet)
    sh._link_changed("not a link"); assert sh.video_id is None and not sh.primary.isEnabled()
    assert sh.link_hint.text() == t.LINK_ERROR and sh.link_hint.property("error") is True
    sh.link_input.setText(link); sh._link_changed(link); assert sh.primary.isEnabled()
    sh.title_input.setText(title)
    sh.on_primary(); assert sh._step == 2 and sh.secondary.text() == "Back"
    assert not sh.primary.isEnabled(), "nothing ticked yet (2 categories)"
    sh.on_secondary(); assert sh._step == 1; sh.on_primary()          # Back and forth
    for check in sh.checks: check.setChecked(check.category_id in picks)
    sh._validate(); assert sh.primary.isEnabled()
    sh.on_primary(); assert win._overlay is None
add_song("https://youtu.be/aaaaaaaaaaa", "", [cat_a.id])
add_song("https://www.youtube.com/watch?v=bbbbbbbbbbb", "My B", [cat_a.id, cat_b.id])
add_song("https://youtu.be/ccccccccccc", "", [cat_a.id])
card_a, card_b = win.cards[cat_a.id], win.cards[cat_b.id]
rows = card_a.list.rows
assert [r.video_id for r in rows] == ["ccccccccccc", "bbbbbbbbbbb", "aaaaaaaaaaa"], "newest on top"
assert [r.pos_label.text() for r in rows] == ["1", "2", "3"]
assert [r.video_id for r in card_b.list.rows] == ["bbbbbbbbbbb"]
assert rows[1].title_label.full_text == "My B", "custom title shown"
print("3. Add Song (2 steps, multi-category, newest at top): ok")

# 4. Empty title → YouTube's title once the lookup lands
row_c = rows[0]
assert row_c.title_label._full == "Looking up title…" and row_c.title_label.property("pending")
fetcher.info["ccccccccccc"].update(title="Song C", channel="Chan", duration=245)
while fetcher.is_pending("ccccccccccc"): fetcher._finish("ccccccccccc")
assert row_c.title_label._full == "Song C" and row_c.duration.text() == "4:05"
assert row_c.title_label.property("pending") is False
print("4. Auto title + length from lookup: ok")

# 5. Double-click number → send to position n
row_a = card_a.list.row_for(lib.categories[0].song_ids[2])          # currently #3
row_a._edit_position(); assert row_a.pos_label.isHidden() and row_a.pos_edit._open
row_a.pos_edit.setText("1"); row_a.pos_edit._finish(True)
assert [r.video_id for r in card_a.list.rows] == ["aaaaaaaaaaa", "ccccccccccc", "bbbbbbbbbbb"]
assert [r.pos_label.text() for r in card_a.list.rows] == ["1", "2", "3"]
assert not row_a.pos_label.isHidden() and row_a.pos_edit.isHidden()
row_a._edit_position(); row_a.pos_edit.setText("2"); row_a.pos_edit._finish(False)   # Esc
assert card_a.list.rows[0] is row_a, "cancel leaves it in place"
print("5. Double-click number → move to position: ok")

# 6. Double-click title → rename; shows everywhere the song appears
row_b = card_a.list.row_for(cat_b.song_ids[0]); row_b_other = card_b.list.rows[0]
row_b._edit_title(); row_b.title_edit.setText("Renamed B"); row_b.title_edit._finish(True)
assert row_b.title_label._full == row_b_other.title_label._full == "Renamed B"
row_b._edit_title(); row_b.title_edit.setText(""); row_b.title_edit._finish(True)       # clear
assert lib.song(row_b.song_id).title == ""
print("6. Double-click title → rename (synced across categories): ok")

# 7. Drag: fake geometry so rows sit at 0, 54, 108 (centers 26, 80, 134)
class P:  # point
    def __init__(s, y): s._y = y
    def y(s): return s._y
    def center(s): return s
lst = card_a.list
for i, r in enumerate(lst.rows): r.geometry = (lambda i=i: P(i * 54 + 26))
lst.mapFromGlobal = lambda p: P(p)
first = lst.rows[0]; order0 = [r.song_id for r in lst.rows]
lst.begin_drag(first); assert first.property("dragging") is True
lst.drag_to(100)                     # past row 2's center (80), not row 3's (134)
assert lst.rows[1] is first and [r.pos_label.text() for r in lst.rows] == ["1", "2", "3"]
lst.end_drag(); assert first.property("dragging") is False
assert lib.categories[0].song_ids == [order0[1], order0[0], order0[2]], "drag order saved"
print("7. Drag handle reorder → saved: ok")

# 8. Play without mpv installed → clear message, state reset
lst.rows[0]._toggle_play()
assert ctx.player.current == "" and "mpv" in win.toast.text()
print("8. Play button without mpv → install hint: ok")

# 9. Remove a song, delete a category, reload from disk
win.cards[cat_b.id].list.removeRequested.emit(cat_b.song_ids[0])
assert win.cards[cat_b.id].empty.isVisible() and not win.cards[cat_b.id].list.rows
win.confirm_delete_category(cat_b.id); win._overlay.card.on_primary()
assert list(win.cards) == [cat_a.id] and win._overlay is None
reloaded = t.Library(t.LIBRARY_FILE)
assert [c.title for c in reloaded.categories] == ["Late-night drives"]
assert reloaded.categories[0].song_ids == lib.categories[0].song_ids
print("9. Remove song / delete category / persisted: ok")

# 10. Fresh window on the saved library shows rows straight away
win2 = t.MainWindow(t.Ctx())
assert [r.video_id for r in next(iter(win2.cards.values())).list.rows] == \
       [lib.song(s).video_id for s in lib.categories[0].song_ids]
print("10. Restart restores the grid: ok")
