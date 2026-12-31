"""The message about missing packages must come up itself: it is all a person sees on a new PC."""
import sys
import types

from openzoom_app import bootstrap


def ask(monkeypatch, system):
    said = []
    box = types.SimpleNamespace(showerror=lambda title, text: said.append(text), askyesno=lambda title, text: said.append(text) and False)
    tk = types.ModuleType("tkinter")
    tk.Tk = lambda: types.SimpleNamespace(withdraw=lambda: None)
    tk.messagebox = box
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    monkeypatch.setattr(bootstrap, "missing", lambda: ["bleak"])
    monkeypatch.setattr(bootstrap, "os", types.SimpleNamespace(name=system))
    assert bootstrap.ensure() is False
    return said


def test_missing_packages_are_said_on_linux(monkeypatch):
    said = ask(monkeypatch, "posix")
    assert len(said) == 1 and "\n\npython3 -m venv" in said[0]


def test_missing_packages_are_asked_on_windows(monkeypatch):
    said = ask(monkeypatch, "nt")
    assert len(said) == 1 and said[0].count("\n") == 1
