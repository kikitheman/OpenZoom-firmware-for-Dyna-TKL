# Investigation: USB image upload (zoom-sync 0xFC pages) does not work

Dates 2026-12-06. Tags: V = verified on hardware, I = inference, U = unknown.
Sources: zoom-sync branch `feat/zoom-tkl-dyna` (MIT), our `zd_screen_hid.c`, tests on the owner's keyboard.

## Verdict
USB upload fails inside the screen module: frames arrive and are checked, but valid 0xFC frames are silently ignored. The
screen module probably does not take 0xFC uploads over the UART in this version (U). The Bluetooth route works and is the supported
way to upload images ([tools/zoom_ble_upload.py](../tools/zoom_ble_upload.py)). USB upload is parked unless new evidence appears.

## What zoom-sync sends (V from its source)
- Host report: `1C, subtype 2, bytes 2-4 zero, byte 5 = 4+payload+1, CRC, A5 FC 00 len payload checksum`.
  Page frame = `A5 FC 00 13 | 00 idxHi idxLo | 16 data | cks` (24 bytes, one report). End marker = page `0xFFFF`.
- Stream = 452-byte header + RGB565 little-endian frames, 16 bytes per page, about 6900 pages for one 320x172 frame, one HID round trip per page.
- Its header is almost all zero (bytes 360-363 = 452, bytes 400 and 403 = 1).
- It waits for a `0x1C` report with byte 9 = 0xFC after every page.

## What we measured
1. **The screen sees our frames and our forwarding works (V).** Every valid A5 frame the screen knows is answered with the same command and
   payload `fe 00` (seen for 0x35 and 0x38). A frame with a wrong checksum is answered with payload `fd 00`, including for cmd 0xFC.
   The bad-checksum FC test came back both as a `BA`-prefixed report and as a 0x1C report with byte 9 = 0xFC.
2. **Valid 0xFC frames get no reply (V).** Tried with good checksums: page 0 with zero data; a BLE-style header on the first page; page 1;
   payload `00`; `00 00 00`; first byte 1; end marker; waits of 1 to 10 s. The screen consumed the frames and stayed silent.
   Screen state was unchanged and nothing was written (the previous GIF kept playing). The silence does not look like a parser error (I: a state gate or unsupported command).
3. **Header alone does not help (V).** Sending the header used by the working BLE upload (magic bytes, 320x172 fields, offset list) as 0xFC pages with no handshake changed nothing.
4. **Restarting the screen module does not help (V, owner approved).** `A5 34 00 02 00 01` was accepted (`fe 00`); after 12 s the info query (`FB`) answered normally, then page 0 still got no reply.
5. **BLE dial mode does not unlock UART upload (V).** With a BLE connection open and dial mode started, USB pages 0 and 1 still got no reply.
6. **Info reply decoded (V):** `FB` reply payload = `fe, 07, 5 address bytes, 00, 00, version`. Our unit reports version 14. The five address bytes match the
   screen module's BLE address, so the UART link and the BLE radio belong to the same module.
7. **The vendor web configurator has no image upload on USB (owner).** So the original keyboard may not support this path either.

## Mapping to the working BLE upload (I)
| | BLE (works) | USB zoom-sync (fails) |
|---|---|---|
| Handshake | status query, dial mode, erase, status poll, data | none: page 0 sent straight away |
| Header | 452 bytes with magic, 320x172 fields, frame offset list | almost all zero |
| Transport | 243-byte writes, 4 KB blocks, ack per block | 16-byte pages over A5 FC frames |

The missing piece on USB is probably a handshake that has no known A5 equivalent.

## Possible next experiments (not run)
- Logic-analyser capture of the screen UART (PB6/PB4, 115200 8N1) while a working upload path is used, if one is ever found.
- A firmware variant that pauses the 0x35 status frames during an upload (page 0 alone already gets no reply in a quiet window, so unlikely to help).
- Do not send unknown commands or `0xBA` host reports: the target of those is unknown and could be a flash chip.

## BLE route (summary)
GATT service `1f40eaf8-aab4-14a3-f1ba-f61f35cddbaa`, write characteristic `1f400001`, notify `1f400002`, GIF data write `1f400003`;
outer packet `88 00 00 | length | XOR | payload`; media is RGB565, 320x172. The PC tool implements this and the owner confirmed images show.
Never send anything beyond the documented upload commands; the same service may carry update commands.
