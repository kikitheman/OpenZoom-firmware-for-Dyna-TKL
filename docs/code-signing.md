# Code signing policy

The Windows PC app (`OpenZoomTKLToolbox.exe`) is built by GitHub Actions from the source in this repository
(`.github/workflows/release.yml`, `tools/make_pcapp_package.sh`). Release builds are meant to be signed through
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
The PC app uses two internet services: Open-Meteo.com for the weather (city name or coordinates the user entered) and GitHub, to look
for newer versions and, when asked, to download them, themes and word lists for auto-correct. Optional full CPU sensors use a helper that listens on `127.0.0.1` only and needs a
one-time Windows administrator prompt that the user must confirm. The app does not collect, store or transmit personal data.

This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it.

## Setting up signing (maintainer checklist)
The workflow already contains the signing step. It runs only when the repository variable `SIGNPATH_ORGANIZATION_ID` is set.

1. Apply for a free certificate at <https://signpath.org/apply> (needs a public, OSI-licensed project with releases).
2. In SignPath: create the project with slug `OpenZoom`, link GitHub.com as trusted build system, and add an artifact
   configuration whose root is `<zip-file>` containing `OpenZoomTKLToolbox.exe` (Authenticode).
3. Add a signing policy with slug `release-signing` (manual approval).
4. In GitHub: add the secret `SIGNPATH_API_TOKEN` and the variable `SIGNPATH_ORGANIZATION_ID`.
5. Tag a release. Approve the request in SignPath. The workflow packs the signed exe.

Until then the exe is unsigned and the release notes say so.

## Not affiliated
OpenZoom is an independent project. It is not made, endorsed or supported by Meletrix. See `DISCLAIMER.md`.

_When signing is approved, this page will also carry the statement SignPath Foundation requires: "Free code signing provided by
SignPath.io, certificate by SignPath Foundation"._
