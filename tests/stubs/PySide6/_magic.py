"""Fake Qt: every Qt call is a harmless no-op; widget-ish state is remembered."""
class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return Magic
    def __or__(cls, other): return Magic
    __ror__ = __or__

class _Call:
    def __call__(self, *a, **k): return Magic()
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return _Call()

class Magic(metaclass=_Meta):
    def __init__(self, *a, **k):
        self._parent = a[0] if a and isinstance(a[0], Magic) else None
        self._st = {"text": a[0] if a and isinstance(a[0], str) else "", "checked": False,
                    "enabled": True, "hidden": False, "props": {}, "w": 0, "h": 0}
    def __getattr__(self, name):
        if name.startswith("__") or name in ("_st", "_parent"):
            raise AttributeError(name)
        return _Call()
    # remembered widget state
    def text(self): return self._st["text"]
    def setText(self, t): self._st["text"] = t
    def isChecked(self): return self._st["checked"]
    def setChecked(self, v):
        self._st["checked"] = bool(v)
        for slot in self.__dict__.get("_toggled_slots", []): slot(bool(v))
    def isEnabled(self): return self._st["enabled"]
    def setEnabled(self, v): self._st["enabled"] = bool(v)
    def show(self): self._st["hidden"] = False
    def hide(self): self._st["hidden"] = True
    def setVisible(self, v): self._st["hidden"] = not v
    def isHidden(self): return self._st["hidden"]
    def isVisible(self): return not self._st["hidden"]
    def property(self, n): return self._st["props"].get(n)
    def setProperty(self, n, v): self._st["props"][n] = v
    def setFixedHeight(self, h): self._st["h"] = h
    def setFixedWidth(self, w): self._st["w"] = w
    def height(self): return self._st["h"]
    def width(self): return self._st["w"]
    def parentWidget(self): return self._parent
    def setParent(self, p): self._parent = p
    # operators
    def __call__(self, *a, **k): return Magic()
    def __bool__(self): return True
    def __iter__(self): return iter(())
    def __int__(self): return 0
    def __float__(self): return 0.0
    def __index__(self): return 0
    def __lt__(self, o): return False
    __gt__ = __le__ = __ge__ = __lt__
    def _m(self, *o): return Magic()
    __or__ = __ror__ = __and__ = __add__ = __radd__ = __sub__ = __rsub__ = _m
    __mul__ = __rmul__ = __truediv__ = __rtruediv__ = __floordiv__ = __neg__ = _m
    def __hash__(self): return id(self)
    def __eq__(self, o): return self is o

def make_module_getattr(module):
    def __getattr__(name):
        if name.startswith("__"): raise AttributeError(name)
        cls = type(name, (Magic,), {})
        setattr(module, name, cls)
        return cls
    return __getattr__
