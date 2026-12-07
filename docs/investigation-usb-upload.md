# Investigation: image upload through the keyboard (USB, 0xFC pages) does not work

2026-12-06. Tags: V = verified on hardware, I = inference, U = unknown.

## Verdict
Uploading an image over the keyboard's UART link to the screen module fails inside the module: frames arrive and are checked,
but valid 0xFC (media upload) frames are silently ignored. Upload over the module's own Bluetooth LE radio works and is the
supported way ([lcd.md](lcd.md)). USB upload is parked unless new evidence appears.

## What was tried
The zoom-sync project (MIT) describes the upload as pages of 16 bytes behind a 452-byte header, sent as `0xFC` frames through
the keyboard, one USB round trip per page, ending with page `0xFFFF`.

1. The module sees our frames and the passthrough works (V). Every valid A5 frame it knows is answered with the same command and
   payload `fe 00`; a frame with a wrong checksum is answered with payload `fd 00`.
2. Valid 0xFC frames get no reply (V). Tried with good checksums: page 0 with zero data, a header like the working BLE upload,
   other first bytes, an end marker, waits of 1 to 10 s. The module consumed the frames and stayed silent, and nothing was
   written (the previous GIF kept playing).
3. Restarting the screen module (`A5 34 ...`) did not help (V, owner approved).
4. Opening a BLE connection and dial mode first did not unlock the UART upload (V).
5. The info reply (`0xFB`) decodes as `fe 07 <5 address bytes> 00 00 <version>`; the five bytes match the module's BLE address,
   so the UART link and the BLE radio belong to the same module (V).

## Difference to the working BLE upload (I)
BLE has a handshake (status query, dial mode, erase, status poll) and a fully filled header; the zoom-sync stream has neither.
The missing piece on UART is probably a handshake with no known equivalent.

## Not tried
A logic-analyser capture of the UART while a working upload path exists, if one is ever found. Do not send unknown commands:
the target of some of them is unknown and could be a flash chip or a module update.
