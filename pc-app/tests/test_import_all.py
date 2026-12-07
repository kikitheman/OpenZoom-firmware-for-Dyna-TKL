import importlib
import pkgutil

import openzoom_app


def test_every_module_imports():
    """Catches syntax errors in modules the other tests do not import (GUI tabs)."""
    for m in pkgutil.iter_modules(openzoom_app.__path__):
        if m.name != "__main__":  # __main__ starts the app
            importlib.import_module("openzoom_app." + m.name)
