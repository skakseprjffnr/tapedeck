import sys
from ._magic import Magic, make_module_getattr

class _Bound:
    def __init__(self): self.slots = []
    def connect(self, slot, *a): self.slots.append(slot)
    def disconnect(self, *a): self.slots.clear()
    def emit(self, *args):
        for slot in list(self.slots): slot(*args)

class Signal:
    def __init__(self, *types): self.name = None
    def __set_name__(self, owner, name): self.name = name
    def __get__(self, obj, objtype=None):
        if obj is None: return self
        signals = obj.__dict__.setdefault("_signals", {})
        return signals.setdefault(self.name, _Bound())

__getattr__ = make_module_getattr(sys.modules[__name__])
