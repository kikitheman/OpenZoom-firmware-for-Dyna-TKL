"""The separate themes download: which release it takes, and what it lets out of the zip."""
import io
import zipfile

import pytest

from openzoom_app import private_themes, themepack, updater
from openzoom_app import screentheme as T


def _asset(name):
    return {"name": name, "size": 10, "browser_download_url": "u:" + name}


def test_the_newest_release_that_has_themes():
    old = {"assets": [_asset("OpenZoom-themes-v1.1.0.zip"), _asset("OpenZoom-themes-v1.1.0.zip.sha256")]}
    releases = [{"draft": True, "assets": old["assets"]}, {"assets": [_asset("OpenZoomTKLToolbox-v1.1.1-windows.zip")]}, old]
    assert themepack.find(releases)[0] is old
    beta = {**old, "tag_name": "v1.2.0-beta.1", "prerelease": True}
    assert themepack.find([beta] + releases, beta=False)[0] is old and themepack.find([beta] + releases, beta=True)[0] is beta
    with pytest.raises(updater.UpdateError):
        themepack.find(releases[:2])


def test_only_good_themes_come_out_and_never_by_the_paths_in_the_zip(tmp_path):
    theme = T.theme_from_options(T.options()).build()
    z = tmp_path / "t.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("pack/Good.ozt", theme)
        f.writestr("../../Climb.ozt", theme)
        f.writestr("pack/Broken.ozt", b"not a theme")
        f.writestr("pack/README.txt", "x")
    out = tmp_path / "a" / "b"
    assert themepack.unpack(z, out) == 2
    assert sorted(p.name for p in out.iterdir()) == ["Climb.ozt", "Good.ozt"]
    assert not (tmp_path / "Climb.ozt").exists()


def test_the_button_on_the_theme_page(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    import time

    from PySide6.QtGui import QGuiApplication          # one with graphics: a later test in the same run opens the window

    from openzoom_qt import themebridge
    app = QGuiApplication.instance() or QGuiApplication([])
    monkeypatch.setattr(private_themes, "folder", lambda: tmp_path)

    def fetch(progress):
        progress(1, 2)
        private_themes.included().mkdir(parents=True)
        (private_themes.included() / "New.ozt").write_bytes(T.theme_from_options(T.options()).build())
        return 1
    monkeypatch.setattr(themepack, "fetch", fetch)
    b = themebridge.ThemeBridge()
    b.downloadThemes()
    end = time.time() + 5
    while b.themesBusy and time.time() < end:
        app.processEvents()
        time.sleep(0.01)
    assert not b.themesBusy and b.message.startswith("1 themes added") and "Included: New" in b.presetNames
