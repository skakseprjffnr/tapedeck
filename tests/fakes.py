"""Stand-ins for QProcess and QTimer, shared by the tests."""
import os as _os
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
HERE = _os.path.dirname(_os.path.abspath(__file__))
os = _os
import sys
sys.path.insert(0, ROOT)
import tapedeck as t

class FakeProcess:
    class ExitStatus: NormalExit = "normal"; CrashExit = "crash"
    class ProcessError: FailedToStart = "failed-to-start"; Crashed = "crashed"
    class ProcessChannelMode: MergedChannels = "merged"
    all = []
    finished = t.Signal(int, object); errorOccurred = t.Signal(object)
    readyReadStandardOutput = t.Signal(); readyReadStandardError = t.Signal()
    def __init__(self, parent=None):
        self.program, self.args, self.out, self.err = None, [], b"", b""
        self.started = self.killed = self.terminated = False
        FakeProcess.all.append(self)
    def setProgram(self, p): self.program = p
    def setArguments(self, a): self.args = list(a)
    def setProcessChannelMode(self, m): pass
    def start(self, *a): self.started = True
    def readAllStandardOutput(self): d, self.out = self.out, b""; return d
    def readAllStandardError(self): d, self.err = self.err, b""; return d
    def terminate(self): self.terminated = True
    def kill(self): self.killed = True
    def waitForFinished(self, ms=0): return True
    def deleteLater(self): pass
    def exit(self, code, status="normal"): self.finished.emit(code, status)

class FakeTimer:
    def __init__(self): self.ms = None
    def start(self, ms=None): self.ms = ms if ms is not None else 0
    def stop(self): self.ms = None
    def isActive(self): return self.ms is not None
