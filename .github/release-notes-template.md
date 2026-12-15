## OpenZoom @TAG@@KIND@

Open-source QMK firmware and Windows PC app for the **Meletrix Zoom TKL Dyna** (AT32F405).
Built by GitHub Actions from this tag: the files below are what the workflow produced, and the hashes at the end are theirs.

> **No warranty. Provided as is, use at your own risk.** Flashing can leave the keyboard unusable until it is recovered.
> If something goes wrong, follow the recovery procedure in [docs/flashing.md](docs/flashing.md) and flash the **stock firmware
> from the vendor** (your own backup, or the vendor's official download). Not affiliated with or supported by Meletrix.
> See [DISCLAIMER.md](DISCLAIMER.md).

### Easy install (Windows)
Download **OpenZoom-TKL-Dyna-@TAG@-windows-flasher.zip**, unzip it, double-click **Flash_OpenZoom.bat** and follow the window
(DFU mode: hold **Left Shift + Right Shift + B**). It checks the checksum and saves a backup of your current firmware first.

### PC app: OpenZoomTKL Toolbox (Windows)
**OpenZoomTKLToolbox-@TAG@-windows.zip**: `OpenZoomTKLToolbox.exe` (no installer) with the `licenses` folder, disclaimer and README. Keep the
`licenses` folder with the exe. @SIGNING@ Update the firmware and the app together.

### Screen firmware
**openzoom_screen_@TAG@.bin** is the firmware of the screen module (FR8008HP). Easiest: PC app, Theme tab, **Update screen firmware...**
(needs the keyboard firmware of this release). See [docs/screen-update.md](docs/screen-update.md).

### What is new
@CHANGELOG@

### Known limitations
See [docs/user-guide.md](docs/user-guide.md#known-limitations) and [docs/testing.md](docs/testing.md) for what is and is not tested on hardware.

### Code signing policy
See [docs/code-signing.md](docs/code-signing.md).

### SHA-256
```
@HASHES@
```
