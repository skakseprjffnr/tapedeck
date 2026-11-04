import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, sys, tempfile, time
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
from test_queue import FakeEngine
print("---- UI ----")

ctx = t.Ctx()
eng = FakeEngine(); ctx.player = t.Player(ctx.library, engine=eng)
wanted = []; ctx.cache.want = lambda vid, priority, force=False: wanted.append((vid, priority))
lib, player = ctx.library, ctx.player
gym = lib.add_category("Gym", "Loud songs"); chill = lib.add_category("Chill")
for i, d in enumerate((200, 190, 230)): lib.add_song(f"g{i:010d}", f"G{i}", [gym.id], channel=f"Band {i}", duration=d)
lib.add_song("c0000000000", "C0", [chill.id])
gym.song_ids.reverse()                                            # G0, G1, G2
win = t.MainWindow(ctx); ctx.window = win
bar, side = win.transport, win.sidebar

assert list(side.tabs) == [gym.id, chill.id] and side.tabs[gym.id]._count == "3" and side.tabs[chill.id]._count == "1"
assert side.all_tab.isChecked() and not side.tabs[gym.id].isChecked()
assert win.home_meta.text() == "2 categories, 4 songs, at least 10 min" and win.current_page == "", win.home_meta.text()
assert bar.title._full == "Nothing playing" and bar.title.property("idle") is True and not bar.play_button.isEnabled()
print("1. sidebar lists each category with its song count; transport idle: ok")

side._clicked(gym.id)            # what the tab's click runs
page = win.pages[gym.id]
assert win.current_page == gym.id and side.tabs[gym.id].isChecked() and not side.all_tab.isChecked()
assert page.title.text == "Gym" and page.subtitle.text == "Loud songs" and page.meta.text() == "3 songs, 10 min"
assert [r.title_label._full for r in page.list.rows] == ["G0", "G1", "G2"]
assert all(r.wide and r.channel is not None for r in page.list.rows) and page.list.rows[1].channel._full == "Band 1"
assert {v for v, p in wanted if p == t.Priority.VISIBLE} == {f"g{i:010d}" for i in range(3)}, "page's songs saved first"
lib.move_song(gym.id, page.list.rows[2].song_id, 1)
assert [r.title_label._full for r in page.list.rows] == ["G2", "G0", "G1"]
assert [r.title_label._full for r in win.cards[gym.id].list.rows] == ["G2", "G0", "G1"], "card in step"
print("2. a category's own page: big heading, length, wide rows with channel; edits stay in step: ok")

t.toggle_category_play(player, gym.id)   # the page's ▶
assert player.mode_in(gym.id) == "order" and bar.title._full == "G2" and bar.play_button.isEnabled()
assert bar.status._full == "1 of 3 in Gym", "no 'Starting…' flash for songs that start at once"
bar._loading_since -= 1.0; bar.refresh(); assert bar.status._full == "Starting…"
eng.slow_start = True; bar.refresh(); assert bar.status._full.startswith("Starting… a song's first play")
eng.slow_start = False
eng.phaseChanged.emit(player.current, "playing")
assert bar.status._full == "1 of 3 in Gym" and bar.play_button.kind == "pause"
assert side.tabs[gym.id]._activity == "playing" and side.tabs[chill.id]._activity == ""
print("3. transport shows the song and queue; 'Starting…' only if starting is slow: ok")

eng.paused = True; player.state.emit()
assert bar.play_button.kind == "play" and side.tabs[gym.id]._activity == "paused"
player.toggle_pause(); assert eng.calls[-1] == ("pause", False)   # the bar's ⏯
eng.paused = False; player.state.emit(); assert bar.play_button.kind == "pause"
player.position.emit(65.0, 230.0)
assert bar.elapsed.text() == "1:05" and bar.total.text() == "3:50" and bar.seek._duration == 230.0
assert bar.seek.isEnabled()
bar._preview_changed(150.0); assert bar.elapsed.text() == "2:30", "dragging previews the time"
player.position.emit(66.0, 230.0); assert bar.elapsed.text() == "2:30", "…and isn't overwritten mid-drag"
bar._preview_changed(None); bar.seek.seekRequested.emit(150.0)
assert eng.calls[-1] == ("seek", 150.0) and bar.elapsed.text() == "1:06"
print("4. pause/play, locator times, drag preview and seeking: ok")

bar.volume.valueChanged.emit(35); assert eng.volume == 35
player.state.emit(); assert bar.mute_button.kind == "volume-low"
player.set_muted(not player.muted); assert eng.muted; player.state.emit()   # the speaker button
assert bar.mute_button.kind == "volume-mute" and bar.volume._muted
bar.volume.valueChanged.emit(70); assert not eng.muted and eng.volume == 70, "moving the slider unmutes"
player.state.emit(); assert bar.mute_button.kind == "volume-high"
print("5. volume slider and mute button: ok")

win.show_page("")
assert win.current_page == "" and side.all_tab.isChecked()
win.reveal_playing()
assert win.current_page == gym.id, "clicking the song opens its category's page"
print("6. clicking the transport's song opens its category page: ok")

win.open_add_song()
sheet = win._overlay.card
assert [c.category_id for c in sheet.checks if c.isChecked()] == [gym.id], "the open page's category is pre-ticked"
sheet._link_changed("https://youtu.be/zzzzzzzzzzz")
assert ("zzzzzzzzzzz", t.Priority.NOW) in wanted, "saving starts as soon as the link is pasted"
win._toggle_pause(); assert eng.calls[-1][0] != "pause", "space doesn't toggle playback while a prompt is open"
win._overlay.dismiss(); win._toggle_pause(); assert eng.calls[-1] == ("pause", True)
eng.position = 60.0; win._seek_by(5.0); assert eng.calls[-1] == ("seek", 65.0)
print("7. add-song preselects the page's category, saves on paste; shortcuts respect prompts: ok")

player.stop()
win.show_page(chill.id); lib.delete_category(chill.id)
assert chill.id not in win.pages and chill.id not in side.tabs and win.current_page == "" and side.all_tab.isChecked()
assert win.home_meta.text() == "1 category, 3 songs, 10 min", win.home_meta.text()
print("8. deleting the open category returns to all categories: ok")

real = t.AudioCache(t.AUDIO_DIR, ctx.settings); ctx.cache = real
side.status.ctx = ctx
for vid in ("g0000000000", "g0000000001"):
    path = t.AUDIO_DIR / f"{vid}.webm"; path.write_bytes(b"x" * 2_000_000); real._remember(vid, path)
side.status.refresh()
assert side.status.line1 == "Some songs couldn't be saved" and side.status.line2 == "2 of 3 songs, 4 MB"
assert abs(side.status.progress - 2 / 3) < 1e-9
real.enabled = False; side.status.refresh(); assert side.status.line1 == "Saving songs is off" and side.status.progress is None
real.enabled = True; path = t.AUDIO_DIR / "g0000000002.webm"; path.write_bytes(b"x"); real._remember("g0000000002", path)
side.status.refresh(); assert side.status.line1 == "Ready for instant play"
print("9. sidebar footer reports saved songs and disk use: ok")
