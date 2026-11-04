import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, sys, tempfile
from pathlib import Path
base = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = base + "/d"; os.environ["XDG_CACHE_HOME"] = base + "/c"; os.environ["XDG_STATE_HOME"] = base + "/s"
sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
import tapedeck as t
t.missing_tools = lambda: ""
print("---- v0.10: signing in, and the songs folder ----")

class Sig:
    def __init__(self): self.slots = []
    def connect(self, slot): self.slots.append(slot)
    def emit(self, *a):
        for slot in list(self.slots): slot(*a)
started = []
class FakeProcess:
    """Records each yt-dlp a job starts."""
    class ProcessChannelMode: MergedChannels = 1
    class ProcessError: FailedToStart = 0
    class ExitStatus: NormalExit = 0
    def __init__(self, *a):
        self.args, self.finished, self.errorOccurred = [], Sig(), Sig()
        self.readyReadStandardOutput, self.readyReadStandardError = Sig(), Sig()
        self.output = b""
    def setProgram(self, program): self.program = program
    def setArguments(self, args): self.args = list(args)
    def start(self, *a): started.append(self)
    def readAllStandardOutput(self): return self.output
    def readAllStandardError(self): return b""
    def __getattr__(self, name): return lambda *a, **k: None
real_process = t.QProcess

# ── Every yt-dlp call signs in
t.set_account("firefox", "")
assert t.account_args() == ["--cookies-from-browser", "firefox"] and t.account_label() == "Firefox"
t.QProcess = FakeProcess
from test_queue import FakeEngine
ctx = t.Ctx(); ctx.player = t.Player(ctx.library, engine=FakeEngine())
fetcher = t.MetaFetcher(); fetcher.has_ytdlp = True; fetcher._queue.append("aaaaaaaaaaa"); fetcher._pump()
t.PlaylistJob("PLx", "").start()
t.DownloadJob("bbbbbbbbbbb", Path(base) / "audio", 0).start()
t.ResolveJob("ccccccccccc").start()
t.QProcess = real_process
assert len(started) == 4, len(started)
for process in started:
    args = process.args
    at = args.index("--cookies-from-browser")
    assert args[at + 1] == "firefox" and at < len(args) - 1, args
    assert args[-1].startswith("https://www.youtube.com/"), "the address stays last"
print("1. all four yt-dlp calls (lengths, playlists, saving, playing) sign in with the browser: ok")

cookie_file = Path(base) / "cookies.txt"
cookie_file.write_text("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t0\tSAPISID\tabc\n")
t.set_account("", str(cookie_file))
p1, p2 = FakeProcess(), FakeProcess()
a1, a2 = t.account_args(p1), t.account_args(p2)
copy1, copy2 = Path(a1[1]), Path(a2[1])
assert a1[0] == "--cookies" and copy1 != copy2 and copy1.read_text() == cookie_file.read_text(), "each yt-dlp gets its own copy"
assert copy1.parent == t.cookie_copies_folder() and str(cookie_file) not in a1
p1.finished.emit(0, 0)
assert not copy1.exists() and copy2.exists(), "a copy is deleted when its yt-dlp finishes"
p2.finished.emit(0, 0)
t.set_account("", str(Path(base) / "gone.txt")); assert t.account_args() == []
t.set_account("netscape", ""); assert t.account_args() == [] and t.account_label() == "", "unknown browsers are ignored"
print("2. a cookies file: each yt-dlp gets a private copy, deleted when it finishes; the original is never written: ok")

signed = "# Netscape HTTP Cookie File\n#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t0\t__Secure-3PAPISID\txyz\n"
assert t.youtube_signed_in(signed)
assert t.youtube_signed_in(".youtube.com\tTRUE\t/\tTRUE\t0\tLOGIN_INFO\tv\n")
assert not t.youtube_signed_in(".youtube.com\tTRUE\t/\tTRUE\t0\tPREF\tf6=8\n"), "not a sign-in cookie"
assert not t.youtube_signed_in(".google.com\tTRUE\t/\tTRUE\t0\tSAPISID\tabc\n"), "Google's own, not YouTube's"
assert not t.youtube_signed_in("# .youtube.com\tTRUE\t/\tTRUE\t0\tSAPISID\tabc\n"), "a comment"
assert not t.youtube_signed_in(".youtube.com\tTRUE\t/\tTRUE\t0\tSAPISID\t\n"), "empty"
print("3. a YouTube sign-in is recognized in cookie files (HttpOnly lines too), and look-alikes aren't: ok")

results = []
check = t.AccountCheck("", str(cookie_file), "", None); check.finished.connect(lambda ok, text: results.append((ok, text)))
assert check.judge_file()[0] is True
empty = Path(base) / "empty.txt"; empty.write_text("# Netscape HTTP Cookie File\n")
assert t.AccountCheck("", str(empty), "", None).judge_file() == (False, "That file has no YouTube sign-in. Export the cookies while you're signed in at youtube.com.")
assert "gone" in t.AccountCheck("", str(Path(base) / "nope.txt"), "", None).judge_file()[1]
t.QProcess = FakeProcess; started.clear()
browser_check = t.AccountCheck("firefox", "", "aaaaaaaaaaa", None)
browser_check.finished.connect(lambda ok, text: results.append((ok, text)))
browser_check.start()
run = started[-1]
assert run.args[:4] == ["--cookies-from-browser", "firefox", "--cookies", browser_check.dump]
Path(browser_check.dump).write_text(signed)      # what yt-dlp saves from Firefox
browser_check._done(run)
assert results[-1][0] is True and "Firefox has a YouTube sign-in" in results[-1][1]
assert not Path(browser_check.dump).exists(), "the private copy of the cookies is deleted right away"
nobody = t.AccountCheck("chrome", "", "aaaaaaaaaaa", None); nobody.finished.connect(lambda ok, text: results.append((ok, text)))
nobody.start(); Path(nobody.dump).write_text(".youtube.com\tTRUE\t/\tTRUE\t0\tPREF\tx\n"); nobody._done(started[-1])
assert results[-1] == (False, "Google Chrome isn't signed in to YouTube. Sign in at youtube.com in Google Chrome, then check again.")
t.QProcess = real_process
chrome = t.AccountCheck("chrome", "", "x", None)
t.IS_WINDOWS = True
assert "Use Firefox" in chrome.explain("ERROR: Failed to decrypt with DPAPI", False)
t.IS_WINDOWS = False
assert "python-secretstorage" in chrome.explain("ERROR: failed to decrypt cookie (AES-GCM) because the MAC check failed", False)
assert "no profile" in t.AccountCheck("brave", "", "x", None).explain("could not find brave cookies database in ...", False)
print("4. Check: confirms a sign-in, says when the browser isn't signed in, and explains cookies it can't read: ok")

t.set_account("", "")
lines = ["ERROR: [youtube] abc: Sign in to confirm your age. This video may be inappropriate for some users."]
assert t.describe_failure(lines) == t.age_restricted_hint() and "Sign in under Settings" in t.describe_failure(lines)
t.set_account("firefox", "")
assert "didn't accept the sign-in from Firefox" in t.describe_failure(lines)
assert "not a bot" in t.describe_failure(["ERROR: Sign in to confirm you're not a bot"]), "the bot check isn't mistaken for age"
t.set_account("", "")
print("5. age-restricted songs say how to sign in, or that YouTube refused the sign-in: ok")

# ── Settings: choosing a browser signs in, and songs that failed try again
win = t.MainWindow(ctx); ctx.window = win
cat = ctx.library.add_category("Gym"); ctx.library.add_song("aaaaaaaaaaa", "A", [cat.id])
ctx.cache._retry_at["aaaaaaaaaaa"] = 10 ** 12
asked = []; ctx.cache.want_library = lambda library, *a: asked.append("library")
looked = []; ctx.fetcher.request = lambda vid, *a, **k: looked.append(vid)
win.open_settings(); sheet = win._overlay.card
assert sheet.choice == "" and sheet.account == ("", "")
message = win.apply_account("firefox", "")
assert message == "Signed in with Firefox. Age-restricted songs will try again."
assert ctx.settings.get("account_browser", "") == "firefox" and t.ACCOUNT["browser"] == "firefox"
assert ctx.cache._retry_at == {} and (asked or not ctx.cache.enabled) and looked == ["aaaaaaaaaaa"]
assert win.apply_account("firefox", "") == "", "no change, nothing to do"
assert win.apply_account("", "") == "Not signed in to YouTube any more" and t.account_label() == ""
win._overlay.dismiss()
print("6. choosing a browser in Settings signs in, and failed songs and lengths try again: ok")

opened = []
real_open = t.QDesktopServices.openUrl
t.QDesktopServices.openUrl = staticmethod(lambda url: opened.append(url) or True)
t.QUrl.fromLocalFile = staticmethod(lambda path: ("file", path))
import shutil; shutil.rmtree(t.AUDIO_DIR, ignore_errors=True)
assert t.open_folder(t.AUDIO_DIR) and opened == [("file", str(t.AUDIO_DIR))] and t.AUDIO_DIR.is_dir()
print(f"7. Open folder shows {t.pretty_path(t.AUDIO_DIR)} in the file manager (created if it isn't there yet): ok")
