# SPDX-License-Identifier: GPL-3.0-or-later
"""The themes made by OpenZoom: a separate download, so that the app stays small. They are the OpenZoom-themes-*.zip of a release on
GitHub; a release without one is skipped. They go into "OpenZoom themes/downloaded" in the user's home folder, which outlives an
update of the app, and appear in the list of presets as "Included: <name>". No Qt here."""
import json
import os
import re
import tempfile
import zipfile

from . import private_themes, updater
from . import screentheme as T

API = "https://api.github.com/repos/%s/releases?per_page=30" % updater.REPO
NAME = re.compile(r"OpenZoom-themes-.+\.zip$")
MAX_ZIP = 200_000_000


def find(releases, beta=None):
    """(release, zip asset, checksum asset) of the newest release with themes that this user wants (updater.allowed)."""
    for rel in updater.allowed(releases, beta):
        by = {a["name"]: a for a in rel.get("assets", [])}
        for name, a in by.items():
            if NAME.match(name) and name + ".sha256" in by and a.get("size", 0) <= MAX_ZIP:
                return rel, a, by[name + ".sha256"]
    raise updater.UpdateError("No release with themes found.")


def unpack(zpath, dest) -> int:
    """The themes of the zip into dest, each checked like any theme file from elsewhere. Only the file names are used, never the
    paths in the zip. -> how many."""
    os.makedirs(dest, exist_ok=True)
    n = 0
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            base = info.filename.replace("\\", "/").rsplit("/", 1)[-1]
            if not base.lower().endswith(".ozt") or base.startswith(".") or any(c in '<>:"|?*' for c in base) or info.file_size > T.MAX_IMAGE:
                continue
            part = os.path.join(dest, base + ".part")
            with open(part, "wb") as f:
                f.write(z.read(info))
            try:
                private_themes.read(part)
            except T.ThemeError:
                os.remove(part)                       # made for a newer app, or damaged
                continue
            os.replace(part, os.path.join(dest, base[:-4] + ".ozt"))
            n += 1
    return n


def fetch(progress=None) -> int:
    """Download, check and unpack. -> how many themes there are now. Raises updater.UpdateError."""
    try:
        releases = json.loads(updater._get(API).decode("utf-8"))
    except Exception as e:
        raise updater.UpdateError("Could not reach GitHub: %s" % e)
    rel, asset, sasset = find(releases)
    want = updater.checksum(rel, asset, sasset)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            zpath = os.path.join(tmp, "themes.zip")
            updater.download(asset["browser_download_url"], zpath, progress)
            if updater.sha256_file(zpath) != want:
                raise updater.UpdateError("The downloaded themes do not match their checksum. Nothing was added.")
            n = unpack(zpath, private_themes.included())
    except (OSError, zipfile.BadZipFile) as e:
        raise updater.UpdateError("Could not save the themes: %s" % e)
    if not n:
        raise updater.UpdateError("The download holds no theme this app can use.")
    return n
