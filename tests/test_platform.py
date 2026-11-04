import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, HERE)
from fakes import FakeProcess, t
t.QProcess = FakeProcess
base = Path(tempfile.mkdtemp())

# ── 1. Folders
os.environ.update(XDG_DATA_HOME=str(base / "xd"), XDG_CACHE_HOME=str(base / "xc"), XDG_STATE_HOME=str(base / "xs"))
assert t.user_dir("data") == base / "xd" / "tapedeck" and t.user_dir("tools") == base / "xd" / "tapedeck" / "tools"
t.IS_WINDOWS = True
os.environ.update(APPDATA=str(base / "Roaming"), LOCALAPPDATA=str(base / "Local"))
assert t.user_dir("data") == base / "Roaming" / "Tapedeck"
assert t.user_dir("cache") == base / "Local" / "Tapedeck" / "Cache"
assert t.user_dir("state") == base / "Local" / "Tapedeck" / "Logs"
assert t.user_dir("tools") == base / "Local" / "Tapedeck" / "Tools"
print("1. library and settings in AppData\\Roaming, cache/log/tools in AppData\\Local on Windows: ok")

# ── 2. Hints point at the right fix
assert "Reinstall Tapedeck" in t.install_hint("mpv") and "every day" in t.update_hint()
t.IS_WINDOWS = False
assert t.install_hint("mpv") == "Install it with: sudo pacman -S mpv"
assert t.install_hint("deno") == "Install it with: sudo pacman -S deno yt-dlp-ejs"
assert "pacman -Syu" in t.describe_failure(["[ffmpeg] HTTP error 403 Forbidden"])
print("2. fix-it hints: pacman on Arch, reinstall/auto-update on Windows: ok")

# ── 3. Bundled tools next to Tapedeck.exe, copied where yt-dlp can update itself
app = base / "Program" / "Tapedeck"; (app / "tools").mkdir(parents=True)
(app / "tools" / "yt-dlp.exe").write_bytes(b"old build")
(app / "tools" / "mpv.exe").write_bytes(b"mpv")
sys.frozen, sys.executable = True, str(app / "Tapedeck.exe")
assert t.bundled_tools() == app / "tools"
t.IS_WINDOWS, t.TOOLS_DIR = True, base / "Local" / "Tapedeck" / "Tools"
os.environ["PATH"] = "/usr/bin"
t.setup_tools()
copy = t.TOOLS_DIR / "yt-dlp.exe"
assert copy.read_bytes() == b"old build"
parts = os.environ["PATH"].split(os.pathsep)
assert parts[:3] == [str(t.TOOLS_DIR), str(app / "tools"), "/usr/bin"], parts
copy.write_bytes(b"self-updated"); os.utime(copy, (time.time() + 3600,) * 2)
t.setup_tools(); assert copy.read_bytes() == b"self-updated", "an updated copy isn't replaced by an older bundled one"
(app / "tools" / "yt-dlp.exe").write_bytes(b"newer install"); os.utime(app / "tools" / "yt-dlp.exe", (time.time() + 7200,) * 2)
t.setup_tools(); assert copy.read_bytes() == b"newer install", "a newer Tapedeck brings a newer yt-dlp"
del sys.frozen
print("3. bundled mpv/yt-dlp/deno found; yt-dlp copied somewhere it can update itself; PATH order right: ok")

# ── 4. Tools are launched by full path
bindir = base / "bin"; bindir.mkdir()
fake = bindir / "yt-dlp"; fake.write_text("#!/bin/sh\n"); fake.chmod(0o755)
os.environ["PATH"] = str(bindir)
t.IS_WINDOWS = False
assert t.tool("yt-dlp") == str(fake) and t.tool("mpv") == "mpv"
job = t.ResolveJob("dQw4w9WgXcQ"); job.start(); assert FakeProcess.all[-1].program == str(fake)
print("4. tools run by full path when found: ok")

# ── 5. mpv's control channel
t.IS_WINDOWS = True
ipc = t.MpvIpc()
assert ipc.socket_path == "\\\\.\\pipe\\tapedeck-mpv-" + str(os.getpid()), ipc.socket_path
unlinked = []; real_unlink = os.unlink; os.unlink = lambda p: unlinked.append(p)
ipc._remove_socket(); assert not unlinked, "named pipes aren't files"
t.IS_WINDOWS = False; ipc2 = t.MpvIpc(); ipc2._remove_socket()
assert unlinked == [ipc2.socket_path] and ipc2.socket_path.endswith(".sock")
os.unlink = real_unlink
print("5. mpv control: named pipe on Windows, socket file on Linux:", ipc.socket_path, ": ok")

# ── 6. Saving survives Windows briefly locking the file
target = base / "library.json"; target.write_text("old")
tmp = base / "library.json.tmp"; tmp.write_text("new")
real_replace, calls = os.replace, []
def flaky(a, b):
    calls.append(1)
    if len(calls) < 3: raise PermissionError("in use")
    real_replace(a, b)
os.replace = flaky; t.replace_file(tmp, target); os.replace = real_replace
assert target.read_text() == "new" and len(calls) == 3
os.replace = lambda a, b: (_ for _ in ()).throw(PermissionError("still in use"))
try:
    t.replace_file(tmp, target); raise AssertionError("should give up")
except PermissionError:
    pass
os.replace = real_replace
print("6. saving retries while Windows has the file locked, then reports the error: ok")

# ── 7. yt-dlp keeps itself current on Windows
t.IS_WINDOWS = True
up = t.YtDlpUpdater(); up.stamp = t.TOOLS_DIR / "last-update-check"
assert up.due()
n = len(FakeProcess.all); up.start(); p = FakeProcess.all[-1]
assert len(FakeProcess.all) == n + 1 and p.program == str(copy) and p.args == ["-U"]
p.out = b"Updating to stable@2026.10.27\nUpdated yt-dlp to stable@2026.10.27\n"; p.exit(0)
assert not up.due(), "once a day"
n = len(FakeProcess.all); up.start(); assert len(FakeProcess.all) == n
t.IS_WINDOWS = False; up2 = t.YtDlpUpdater(); up2.stamp = base / "nope"; up2.start()
assert len(FakeProcess.all) == n, "Linux leaves updates to pacman"
print("7. Windows checks for a newer yt-dlp about once a day; Linux doesn't: ok")

# ── 8. The windowed .exe has no console
for h in list(t.log.handlers): t.log.removeHandler(h)
t.STATE_DIR, t.LOG_FILE = base / "logs", base / "logs" / "tapedeck.log"
real_stderr, sys.stderr = sys.stderr, None
t.setup_logging()
sys.stderr = real_stderr
kinds = [type(h).__name__ for h in t.log.handlers]
assert kinds == ["RotatingFileHandler"], kinds
t.log.info("hello from a windowed app")
for h in t.log.handlers: h.flush()
assert "hello from a windowed app" in t.LOG_FILE.read_text()
print("8. without a console, logging goes to the file only: ok")
