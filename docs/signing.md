# Release signing

The app downloads firmware from the newest GitHub release and writes it to the keyboard or its screen. A checksum file
in the same release catches a damaged download, not a release that someone else changed. A signature made with a key
that is not on GitHub catches that too.

**Until a key has been made, nothing is checked beyond the checksum.**

## Once

```powershell
python tools/sign_release.py keygen
```

It asks for a passphrase, writes the private key to `OpenZoom-signing` in your user folder and the public half into
`pc-app/openzoom_app/release_key.py`. Commit that file. Keep a copy of the private key and the passphrase offline: without
them, no update the app accepts can be published again (a new app build with a new public key would be needed).

## Every release

The release workflow makes a draft. Before publishing it, sign the checksum files of the flasher zip, the app zip, the
themes zip and the screen firmware and add the signatures to the draft:

```powershell
gh release download vX.Y.Z --pattern "*.zip.sha256" --pattern "*openzoom_screen_*.sha256" --dir sign
python tools/sign_release.py sign (Get-ChildItem sign\*.sha256).FullName
gh release upload vX.Y.Z (Get-ChildItem sign\*.sig).FullName
```

Compare the downloaded checksums with the files you flashed and tested before signing: the signature says they are yours.

## Limits

- An app built with the key refuses releases without a signature, including the older ones.
- An older signed release could still be offered again as the newest one. It is firmware you made, but not your latest.
- Apps built before the key exists keep checking the checksum only.
- The flasher's `.bat` and files downloaded by hand are not checked by anything but you.
