import sys
from ._magic import Magic, make_module_getattr
__getattr__ = make_module_getattr(sys.modules[__name__])
