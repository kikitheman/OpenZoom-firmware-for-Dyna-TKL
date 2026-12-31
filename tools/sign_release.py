#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Release signing (docs/signing.md). Needs openssl (Git for Windows has it).

  python tools/sign_release.py keygen              once: makes your key (asks for a passphrase) and puts the public
                                                   half into the app
  python tools/sign_release.py sign FILE.sha256..  writes FILE.sha256.sig next to each, to upload with the release
"""
import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "pc-app", "openzoom_app", "release_key.py")
KEY = os.path.join(os.path.expanduser("~"), "OpenZoom-signing", "release_key.pem")


def openssl():
    for p in (shutil.which("openssl"), r"C:\Program Files\Git\usr\bin\openssl.exe", r"C:\Program Files\Git\mingw64\bin\openssl.exe"):
        if p and os.path.isfile(p):
            return p
    sys.exit("openssl was not found (it comes with Git for Windows).")


def keygen(key, public):
    if os.path.exists(key):
        sys.exit("There is a key at %s already. It was not touched." % key)
    os.makedirs(os.path.dirname(key), exist_ok=True)
    subprocess.run([openssl(), "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:3072", "-aes256", "-out", key], check=True)
    out = subprocess.run([openssl(), "rsa", "-in", key, "-noout", "-modulus"], check=True, stdout=subprocess.PIPE, text=True).stdout
    modulus = out.strip().split("=", 1)[1].lower()
    with open(public, encoding="utf-8") as f:
        head = f.read().split("MODULUS = ")[0]
    with open(public, "w", encoding="utf-8", newline="\n") as f:
        f.write(head + 'MODULUS = "%s"\n' % modulus)
    print("Your private key: %s\nKeep a copy somewhere safe and never put it in the repository.\n"
          "The public half is now in %s: commit that file." % (key, public))


def sign(key, files):
    for name in files:
        if not name.endswith(".sha256"):
            sys.exit("%s: sign the .sha256 files of a release." % name)
        subprocess.run([openssl(), "dgst", "-sha256", "-sign", key, "-out", name + ".sig", name], check=True)
        print("wrote", name + ".sig")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("keygen", "sign"))
    ap.add_argument("files", nargs="*")
    ap.add_argument("--key", default=KEY, help="the private key file (default: %(default)s)")
    ap.add_argument("--public", default=PUBLIC, help=argparse.SUPPRESS)
    a = ap.parse_intermixed_args()             # options may stand between "sign" and the files
    if a.command == "keygen":
        keygen(a.key, a.public)
    else:
        sign(a.key, a.files)


if __name__ == "__main__":
    main()
