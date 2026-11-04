import tapedeck as t

class FakeTimer:
    def __init__(self): self.starts = 0
    def start(self, *a): self.starts += 1

class FakeSocket:
    """Stands in for QTcpSocket: records what's written; a buffer limit simulates a slow phone."""
    def __init__(self, data=b"", buffer_limit=None):
        self.data, self.written, self.closed, self.aborted = data, b"", False, False
        self.buffer_limit, self.pending = buffer_limit, 0
    def readAll(self):
        d, self.data = self.data, b""; return d
    def write(self, b):
        self.written += b; self.pending += len(b)
    def bytesToWrite(self):
        return self.pending if self.buffer_limit is not None else 0
    def drain(self):  # the phone received what was queued
        self.pending = 0
    def disconnectFromHost(self): self.closed = True
    def abort(self): self.aborted = True

def connection_for(socket):
    return t._Connection(socket, FakeTimer())
