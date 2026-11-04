import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import json, sys
sys.path.insert(0, HERE)
from fakes import FakeProcess, t
t.QProcess = FakeProcess
t.shutil.which = lambda name: "/usr/bin/" + name

class FakeSocket:
    connected = t.Signal(); readyRead = t.Signal(); errorOccurred = t.Signal(object); disconnected = t.Signal()
    def __init__(self, parent=None): self.written, self.inbox, self.server, self.aborts = [], b"", None, 0
    def connectToServer(self, path): self.server = path
    def abort(self): self.aborts += 1
    def write(self, data): self.written.append(bytes(data))
    def flush(self): pass
    def readAll(self): data, self.inbox = self.inbox, b""; return data
    def feed(self, data): self.inbox += data; self.readyRead.emit()
t.QLocalSocket = FakeSocket

ipc = t.MpvIpc()
events, died = [], []
ipc.received.connect(events.append); ipc.died.connect(died.append)
replies = []
rid = ipc.command("loadfile", "/x/a.webm", "replace", callback=replies.append)   # before mpv is up
proc = FakeProcess.all[-1]
assert proc.program == "/usr/bin/mpv" and proc.started and ipc.running, "launched by full path"
assert f"--input-ipc-server={ipc.socket_path}" in proc.args and "--idle=yes" in proc.args
assert ipc.socket_path.endswith(".sock") and "tapedeck-mpv-" in ipc.socket_path
print("1. first command starts mpv with an IPC socket: ok")

ipc._connect(); sock = ipc._socket
assert sock.server == ipc.socket_path
sock.errorOccurred.emit("ServerNotFoundError")          # mpv hasn't made the socket yet
assert ipc._retry is not None and ipc._tries == 1
ipc._connect(); sock.connected.emit()
sent = [json.loads(line) for line in sock.written]
assert sent[0]["command"] == ["request_log_messages", "warn"]
watched = len(t.MpvIpc.OBSERVED)
assert [c["command"][2] for c in sent[1:1 + watched]] == list(t.MpvIpc.OBSERVED)
assert "loop-file" in t.MpvIpc.OBSERVED, "repeat changed from media keys is noticed"
assert sent[1 + watched] == {"command": ["loadfile", "/x/a.webm", "replace"], "request_id": rid}, "queued command sent after setup"
n = len(sock.written); ipc.set_property("volume", 40)
assert json.loads(sock.written[n])["command"] == ["set_property", "volume", 40], "direct once connected"
print("2. retries until the socket exists; setup, then queued commands: ok")

reply = json.dumps({"request_id": rid, "error": "success", "data": {"playlist_entry_id": 3}}).encode()
start = json.dumps({"event": "start-file", "playlist_entry_id": 3}).encode()
sock.feed(reply[:10]); assert not replies, "waits for the whole line"
sock.feed(reply[10:] + b"\n" + start + b"\n" + b'{"event": "property-change", "na')
assert replies[0]["data"]["playlist_entry_id"] == 3 and events == [{"event": "start-file", "playlist_entry_id": 3}]
sock.feed(b'me": "time-pos", "data": 1.5}\n' + b"not json\n" + b'{"request_id": 999, "error": "success"}\n')
assert events[-1] == {"event": "property-change", "name": "time-pos", "data": 1.5} and len(events) == 2
print("3. splits messages correctly across reads; ignores junk: ok")

proc.out = b"[ao/pipewire] Could not open/initialize audio device -> no sound.\n"
proc.exit(2)
assert not ipc.running and died and "audio device" in died[-1]
ipc.command("stop")
assert FakeProcess.all[-1] is not proc and FakeProcess.all[-1].started, "restarts on the next command"
print("4. mpv crashing is reported and it restarts on demand:", died[-1], ": ok")

new_proc = FakeProcess.all[-1]
ipc._connect(); ipc._socket.connected.emit()
ipc.quit()
assert json.loads(ipc._socket.written[-1]) == {"command": ["quit"]} and not ipc.running
count = len(died); new_proc.exit(0); assert len(died) == count, "quitting isn't a crash"
ipc.command("stop"); assert FakeProcess.all[-1] is new_proc, "no restart after quit"
print("5. quit is clean and final: ok")

ipc2 = t.MpvIpc(); ipc2.start(); p2 = FakeProcess.all[-1]
for _ in range(t.MpvIpc.CONNECT_TRIES):
    ipc2._connect(); ipc2._socket.errorOccurred.emit("ServerNotFoundError")
assert p2.killed, "gives up if the socket never appears"
t.shutil.which = lambda name: None
ipc3 = t.MpvIpc(); gone = []; ipc3.died.connect(gone.append); ipc3.start()
assert gone == ["Playback needs mpv. Install it with: sudo pacman -S mpv"]
print("6. gives up cleanly; missing mpv explained: ok")
