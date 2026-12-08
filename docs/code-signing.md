# Code signing policy

The Windows PC app (`OpenZoomTKLToolbox.exe`) is built by GitHub Actions from the source in this repository
(`.github/workflows/pcapp-windows.yml`, `tools/make_pcapp_package.sh`). Release builds are meant to be signed through
[SignPath.io](https://signpath.io) with a certificate from the [SignPath Foundation](https://signpath.org).
**Status: not signed yet.** The application has not been made, and releases to date are unsigned, so Windows SmartScreen may
warn. The sign-in steps in the workflow are skipped until signing is set up.

The firmware (`.bin`) and the Flasher zip are not code-signed; check them with the published SHA-256 files.

## Roles
| Role | Who |
|---|---|
| Author, maintainer, reviewer and approver of signing requests | Project owner (GitHub: kikitheman) |

Only builds made by the GitHub Actions workflow from a tagged commit of this repository are submitted for signing. Signing
requests are approved manually by the approver above. Contributions are reviewed by the maintainer before merging.

## What is signed
Only `OpenZoomTKLToolbox.exe`, produced by PyInstaller from this repository's `pc-app` folder. It bundles unmodified third-party
libraries (listed in `THIRD_PARTY.md`, texts in `licenses/`). Nothing built elsewhere is signed.

## Privacy
The PC app sends no data anywhere on its own. The only network traffic is the weather lookup that the user starts
(Open-Meteo.com, city name or coordinates). Optional full CPU sensors use a helper that listens on `127.0.0.1` only and needs a
one-time Windows administrator prompt that the user must confirm. The app does not collect, store or transmit personal data.

## Not affiliated
OpenZoom is an independent project. It is not made, endorsed or supported by Meletrix. See `DISCLAIMER.md`.

_When signing is approved, this page will also carry the statement SignPath Foundation requires: "Free code signing provided by
SignPath.io, certificate by SignPath Foundation"._
