import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, ROOT)
import tapedeck as t

ID = "dQw4w9WgXcQ"
# ── Link parsing ──
good = [
    f"https://www.youtube.com/watch?v={ID}", f"youtube.com/watch?v={ID}&list=PL123",
    f"https://youtu.be/{ID}?si=abc", f"https://m.youtube.com/watch?app=desktop&v={ID}",
    f"https://music.youtube.com/watch?v={ID}&feature=share", f"https://www.youtube.com/shorts/{ID}",
    f"https://www.youtube.com/embed/{ID}?start=4", f"https://www.youtube.com/live/{ID}",
    f"  https://www.youtube-nocookie.com/embed/{ID}  ", f"HTTPS://WWW.YOUTUBE.COM/watch?v={ID}",
]
bad = ["", "hello", ID, "https://www.youtube.com/playlist?list=PL1", "https://example.com/watch?v=" + ID,
       "https://youtu.be/short", f"https://www.youtube.com/watch?v={ID}X", "https://www.youtube.com/@channel",
       "http://[::1", "https://youtube.com/shorts/"]
for url in good: assert t.parse_video_id(url) == ID, url
for url in bad: assert t.parse_video_id(url) is None, url
print("parse_video_id: ok", len(good), "good,", len(bad), "bad")

# ── Durations & errors ──
assert t.format_duration(None) == "–:––"
assert t.format_duration(0) == "0:00" and t.format_duration(59) == "0:59"
assert t.format_duration(213) == "3:33" and t.format_duration(3600) == "1:00:00"
assert t.format_duration(3725.6) == "1:02:05"
assert t.clean_error("ERROR: [youtube] dQw4w9WgXcQ: Video unavailable\n") == "Video unavailable"
mpv_err = ("[ytdl_hook] ERROR: [youtube] dQw4w9WgXcQ: Sign in to confirm you're not a bot\n"
           "[ytdl_hook] youtube-dl failed: unexpected error occurred\nFailed to recognize file format.")
assert t.clean_error(mpv_err) == "Sign in to confirm you're not a bot", t.clean_error(mpv_err)
assert t.clean_error("") == ""
print("format_duration / clean_error: ok")

# ── Library ──
tmp = Path(tempfile.mkdtemp()) / "lib" / "library.json"
lib = t.Library(tmp)
events = []
lib.categoriesChanged.connect(lambda: events.append("cats"))
lib.categorySongsChanged.connect(lambda c: events.append(("songs", c)))
lib.songChanged.connect(lambda s: events.append(("song", s)))

a = lib.add_category("  Chill ", " slow ones ")
b = lib.add_category("Gym")
assert a.title == "Chill" and a.subtitle == "slow ones" and events.count("cats") == 2

s1 = lib.add_song("aaaaaaaaaaa", "", [a.id])
s2 = lib.add_song("bbbbbbbbbbb", "  Custom  ", [a.id, b.id], yt_title="YT B", duration=200)
s3 = lib.add_song("ccccccccccc", "", [a.id])
assert a.song_ids == [s3.id, s2.id, s1.id], "new songs go on top"
assert b.song_ids == [s2.id] and s2.title == "Custom"
assert lib.songs[s2.id] is s2, "one shared song across categories"

# move_song: send the 3rd song to position 1; the songs in between shift down
lib.move_song(a.id, s1.id, 1);  assert a.song_ids == [s1.id, s3.id, s2.id]
lib.move_song(a.id, s1.id, 3);  assert a.song_ids == [s3.id, s2.id, s1.id]
lib.move_song(a.id, s3.id, 99); assert a.song_ids == [s2.id, s1.id, s3.id], "clamped to the end"
lib.move_song(a.id, s3.id, 0);  assert a.song_ids == [s3.id, s2.id, s1.id], "clamped to the start"
n = len(events); lib.move_song(a.id, s3.id, 1); assert len(events) == n, "no-op move emits nothing"

# reorder from a drag, and rejection of stale orders
lib.reorder(a.id, [s1.id, s3.id, s2.id]); assert a.song_ids == [s1.id, s3.id, s2.id]
lib.reorder(a.id, [s1.id, s3.id]); assert a.song_ids == [s1.id, s3.id, s2.id], "stale order ignored"

# titles: custom, cleared (falls back), equal to YouTube's (falls back)
lib.set_song_title(s2.id, "Renamed"); assert s2.display_title == "Renamed"
lib.set_song_title(s2.id, "   ");     assert s2.title == "" and s2.display_title == "YT B"
lib.set_song_title(s2.id, "YT B");    assert s2.title == ""

# metadata reaches every song with that video
dup = lib.add_song("aaaaaaaaaaa", "", [b.id])
lib.apply_metadata("aaaaaaaaaaa", "Song A", "Chan", 185)
assert s1.yt_title == dup.yt_title == "Song A" and s1.duration == dup.duration == 185

# persistence round trip + orphan pruning
lib.remove_song(b.id, dup.id)
assert dup.id not in lib.songs, "song in no category is pruned on save"
again = t.Library(tmp)
assert [c.title for c in again.categories] == ["Chill", "Gym"]
assert again.category(a.id).song_ids == a.song_ids
assert again.song(s1.id).yt_title == "Song A" and again.song(s1.id).duration == 185
assert not tmp.with_name("library.json.tmp").exists(), "atomic write cleaned up"

lib.delete_category(b.id)
assert t.Library(tmp).category(b.id) is None and s2.id in t.Library(tmp).songs, "s2 still in Chill"

# a corrupt file is moved aside instead of crashing
tmp.write_text("{ not json")
broken = t.Library(tmp)
assert broken.categories == [] and not tmp.exists()
assert list(tmp.parent.glob("library.broken-*.json")), "backup kept"
print("Library: ok")
