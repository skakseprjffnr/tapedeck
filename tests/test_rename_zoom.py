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
print("---- rename & zoom ----")

ctx = t.Ctx(); eng = FakeEngine(); ctx.player = t.Player(ctx.library, engine=eng)
ctx.cache.want = lambda *a, **k: None
lib = ctx.library
gym = lib.add_category("Gym", "Loud songs")
for i in range(3): lib.add_song(f"g{i:010d}", f"G{i}", [gym.id], duration=200)
win = t.MainWindow(ctx); ctx.window = win

# ── Renaming
renamed = []; lib.categoryRenamed.connect(renamed.append)
lib.rename_category(gym.id, title="  Heavy   lifting  ")
assert gym.title == "Heavy lifting" and renamed == [gym.id]
lib.rename_category(gym.id, title="   "); lib.rename_category(gym.id, title="Heavy lifting")
assert gym.title == "Heavy lifting" and renamed == [gym.id], "empty or unchanged titles are ignored"
lib.rename_category(gym.id, subtitle=""); assert gym.subtitle == "" and len(renamed) == 2, "subtitle can be removed"
assert t.Library(t.LIBRARY_FILE).category(gym.id).title == "Heavy lifting", "saved"
print("1. renaming trims spaces, ignores empty titles, can clear the subtitle, saves: ok")

card = win.cards[gym.id]
assert card.title.text == "Heavy lifting" and card.subtitle.isHidden()
card.title.begin()
assert card.title.label.isHidden() and card.title.editor._open and card.title.editing
card.title.editor.setText("Gym"); card.title.editor._finish(False)          # Esc
assert gym.title == "Heavy lifting" and not card.title.label.isHidden()
card.title.begin(); card.title.editor.setText("Gym"); card.title.editor._finish(True)   # Enter
assert gym.title == "Gym" and card.title.text == "Gym", "double-click, type, Enter"
assert win.sidebar.tabs[gym.id]._text == "Gym", "the sidebar tab follows"
win.show_page(gym.id); page = win.pages[gym.id]
page.title.begin(); page.title.editor.setText("Gym & cardio"); page.title.editor._finish(True)
assert gym.title == "Gym & cardio" and card.title.text == "Gym & cardio" and page.title.text == "Gym & cardio"
t.toggle_category_play(ctx.player, gym.id)
lib.rename_category(gym.id, title="Workout")
assert win.transport.status._full == "1 of 3 in Workout", "the bottom bar follows too"
ctx.player.stop()
print("2. double-click a card or page title to rename; Esc cancels; every view updates: ok")

# ── Zoom: the scale itself
assert t.ZOOM == 1.0 and t.z(52) == 52 and t.z(0) == 0
t.set_zoom(1.5); assert t.z(52) == 78 and t.z(1) == 2 and abs(t.zf(-0.6) + 0.9) < 1e-9
t.set_zoom(0.7); assert t.z(1) == 1, "hairlines never vanish"
assert t.set_zoom(5) == t.ZOOM_MAX and t.set_zoom(0.1) == t.ZOOM_MIN and t.set_zoom(1.234) == 1.23
t.set_zoom(1.5)
css = t.build_stylesheet()
assert "padding: 14px 18px" in css and "border-radius: 14px" in css      # 9px 12px / 9px
assert "width: 15px" in css and "1px solid" not in css.replace("2px solid", "")   # scrollbar 10px; borders 1px -> 2px
t.set_zoom(0.7); assert "1px solid" in t.build_stylesheet(), "at 70% borders stay 1px"
class RecFont(t.QFont):
    def setPixelSize(self, px): self.px = px
    def setLetterSpacing(self, kind, value): self.spacing = value
real_font = t.QFont; t.QFont = RecFont
t.set_zoom(1.3); f = t.make_font(20, tracking=-0.5); assert f.px == 26 and abs(f.spacing - -0.65) < 1e-9
t.set_zoom(0.7); assert t.make_font(8).px == 6, "never smaller than 6 px"
t.QFont = real_font; t.set_zoom(1.0)
print("3. sizes, fonts and the stylesheet scale with the zoom, within sensible limits: ok")

# ── Zoom: rebuilding the window while things keep going
t.toggle_category_play(ctx.player, gym.id); eng.phaseChanged.emit(ctx.player.current, "playing")
win.show_page(gym.id)
old_root, old_card, old_page = win.root, win.cards[gym.id], win.pages[gym.id]
assert old_card.list.rows[0].height() == t.z(t.ROW_H) == 52
win.zoom_by(1); win.zoom_by(1)                       # two notches before the timer fires
assert win._pending_zoom == 1.2 and t.ZOOM == 1.0
win._apply_zoom()
assert t.ZOOM == 1.2 and ctx.settings.get("zoom", 1.0) == 1.2, "applied and remembered"
assert win.root is not old_root and win.cards[gym.id] is not old_card and win.pages[gym.id] is not old_page
assert win.current_page == gym.id and win.sidebar.tabs[gym.id].isChecked(), "same page after zooming"
assert win.cards[gym.id].list.rows[0].height() == 62 and win.sidebar.width() == t.z(t.SIDEBAR_W) == 259
assert ctx.player.queue is not None and win.transport.title._full == ctx.player.current_song.display_title == "G2", "music keeps playing"
assert win.pages[gym.id].list.rows[0].play_button._phase == "playing", "rows show what's playing"
assert win.toast.text() == "Zoom 120%"
win.zoom_by(20); win._apply_zoom(); assert t.ZOOM == t.ZOOM_MAX
win.reset_zoom(); win._apply_zoom(); assert t.ZOOM == 1.0 and win.toast.text() == "Zoom 100%"
print("4. zooming rebuilds the window at the new size; page, playback and highlights carry over: ok")

win.open_add_category(); win.zoom_by(1); assert win._pending_zoom is None, "not while a prompt is open"
win._overlay.dismiss()
win.cards[gym.id].list._drag_row = win.cards[gym.id].list.rows[0]
win.zoom_by(1); assert win._pending_zoom is None, "not mid-drag"
win.cards[gym.id].list._drag_row = None
print("5. zoom waits while a prompt is open or a song is being dragged: ok")

# ── Ctrl+scroll
class Mods:
    def __init__(self, ctrl): self.ctrl = ctrl
    def __and__(self, other): return self.ctrl
class Delta:
    def __init__(self, y): self._y = y
    def y(self): return self._y
class Wheel:
    def __init__(self, y, ctrl=True): self._d, self._m = Delta(y), Mods(ctrl)
    def type(self): return t.QEvent.Type.Wheel
    def modifiers(self): return self._m
    def angleDelta(self): return self._d
class Inside(t.QWidget):
    def window(self): return win
inside, outside = Inside(), t.QWidget()
assert win.eventFilter(inside, Wheel(60)) is True and win._pending_zoom is None, "half a notch: wait"
assert win.eventFilter(inside, Wheel(60)) is True and win._pending_zoom == 1.1, "a full notch zooms in"
win.eventFilter(inside, Wheel(-360)); assert win._pending_zoom == 0.8, "three notches out"
win._pending_zoom = None
assert win.eventFilter(inside, Wheel(120, ctrl=False)) is not True and win._pending_zoom is None, "plain scrolling scrolls"
assert win.eventFilter(outside, Wheel(120)) is not True, "other windows are left alone"
print("6. Ctrl+scroll zooms per notch (trackpads add up); plain scrolling is untouched: ok")

t.set_zoom(1.5)
bar = t.SeekBar(); bar._st["w"] = t.z(216)
assert abs(bar._fraction_at(t.zf(8 + 100)) - 0.5) < 1e-9, "the locator maps clicks correctly when zoomed"
vol = t.VolumeSlider(); vol._st["w"] = t.z(104)
assert vol._value_at(t.zf(7 + 45)) == 50
t.set_zoom(1.0)
print("7. locator and volume clicks land where you click at any zoom: ok")
